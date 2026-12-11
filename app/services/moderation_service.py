# app/services/moderation_service.py
"""Shared moderation logic for banning/unbanning users and enforcing ban state."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import logging
from typing import Any, Dict, Optional, Tuple

from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import PyMongoError

from app.config import settings
from app.services.audit_service import record_audit_event

logger = logging.getLogger(__name__)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def is_user_banned(
    user_doc: Optional[Dict[str, Any]],
    now: Optional[datetime] = None,
) -> Tuple[bool, Optional[Dict[str, Any]]]:
    """Check whether a user currently has an active ban (handles temporary ban expiration)."""
    if not user_doc or not user_doc.get("is_banned"):
        return False, None

    current = _as_utc(now or datetime.now(timezone.utc))
    expires_at = user_doc.get("ban_expires_at")
    if isinstance(expires_at, datetime) and _as_utc(expires_at) <= current:
        return False, None

    ban_info = {
        "ban_type": user_doc.get("ban_type") or ("temporary" if expires_at else "permanent"),
        "ban_reason": user_doc.get("ban_reason") or "Marketplace policy violation",
        "banned_at": user_doc.get("banned_at"),
        "banned_by": user_doc.get("banned_by"),
        "ban_expires_at": expires_at,
    }
    return True, ban_info


async def clear_expired_ban_if_needed(
    db: AsyncDatabase,
    user_id: int,
    user_doc: Optional[Dict[str, Any]],
) -> None:
    """Lazily clear an expired temporary ban flag in MongoDB."""
    if not user_doc or not user_doc.get("is_banned"):
        return
    banned, _ = is_user_banned(user_doc)
    if banned:
        return
    now = datetime.now(timezone.utc)
    try:
        await db.users.update_one(
            {"_id": user_id, "is_banned": True},
            {
                "$set": {
                    "is_banned": False,
                    "ban_expires_at": None,
                    "ban_expired_cleared_at": now,
                    "updated_at": now,
                }
            },
        )
    except PyMongoError:
        logger.exception("Failed to clear expired ban for user %s", user_id)


async def ban_user(
    db: AsyncDatabase,
    *,
    admin_id: int,
    target_user_id: int,
    reason: str,
    duration_hours: Optional[int] = None,
) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """Temporarily or permanently ban a user while protecting admin accounts and user history."""
    clean_reason = (reason or "").strip()
    if len(clean_reason) < 3 or len(clean_reason) > 500:
        return False, "Ban reason သည် စာလုံး ၃ လုံးမှ ၅၀၀ လုံးအတွင်း ဖြစ်ရပါမည်။", None

    if target_user_id == admin_id:
        return False, "Admin သည် မိမိကိုယ်ကိုယ် Ban လုပ်၍ မရပါ။", None

    if target_user_id in settings.admin_telegram_ids:
        return False, "Administrator အကောင့်ကို Ban လုပ်၍ မရပါ။", None

    if duration_hours is not None and duration_hours <= 0:
        return False, "Ban duration သည် 0 ထက် ကြီးရပါမည်။", None

    target_user = await db.users.find_one({"_id": target_user_id})
    if not target_user:
        return False, "အသုံးပြုသူကို ရှာမတွေ့ပါ။", None

    was_banned, prev_info = is_user_banned(target_user)
    now = datetime.now(timezone.utc)
    ban_type = "temporary" if duration_hours else "permanent"
    expires_at = (now + timedelta(hours=duration_hours)) if duration_hours else None

    update_fields = {
        "is_banned": True,
        "ban_type": ban_type,
        "ban_reason": clean_reason,
        "banned_at": now,
        "banned_by": admin_id,
        "ban_expires_at": expires_at,
        "updated_at": now,
    }

    await db.users.update_one({"_id": target_user_id}, {"$set": update_fields})

    await record_audit_event(
        db,
        event_type="admin_ban_user",
        actor_id=admin_id,
        actor_role="admin",
        details={
            "target_type": "user",
            "target_user_id": target_user_id,
            "target_username": target_user.get("username"),
            "ban_type": ban_type,
            "duration_hours": duration_hours,
            "ban_expires_at": expires_at.isoformat() if expires_at else None,
            "reason": clean_reason,
            "from_status": "banned" if was_banned else "active",
            "to_status": "banned",
            "previous_ban": prev_info.get("ban_type") if prev_info else None,
        },
    )

    return True, (
        f"အသုံးပြုသူကို ယာယီ ({duration_hours} နာရီ) Ban ပြီးပါပြီ။"
        if duration_hours
        else "အသုံးပြုသူကို အမြဲတမ်း Ban ပြီးပါပြီ။"
    ), update_fields


async def unban_user(
    db: AsyncDatabase,
    *,
    admin_id: int,
    target_user_id: int,
    reason: Optional[str] = None,
) -> Tuple[bool, str]:
    """Unban a previously banned user and record an audit log."""
    target_user = await db.users.find_one({"_id": target_user_id})
    if not target_user:
        return False, "အသုံးပြုသူကို ရှာမတွေ့ပါ။",

    if not target_user.get("is_banned"):
        return False, "ဤအသုံးပြုသူသည် Ban ခံထားရသူ မဟုတ်ပါ။"

    now = datetime.now(timezone.utc)
    clean_reason = (reason or "Admin unbanned user").strip()[:500]
    prev_ban_type = target_user.get("ban_type", "permanent")
    prev_reason = target_user.get("ban_reason")

    await db.users.update_one(
        {"_id": target_user_id},
        {
            "$set": {
                "is_banned": False,
                "ban_type": None,
                "ban_expires_at": None,
                "unbanned_at": now,
                "unbanned_by": admin_id,
                "unban_reason": clean_reason,
                "updated_at": now,
            }
        },
    )

    await record_audit_event(
        db,
        event_type="admin_unban_user",
        actor_id=admin_id,
        actor_role="admin",
        details={
            "target_type": "user",
            "target_user_id": target_user_id,
            "target_username": target_user.get("username"),
            "reason": clean_reason,
            "previous_ban_type": prev_ban_type,
            "previous_ban_reason": prev_reason,
            "from_status": "banned",
            "to_status": "active",
        },
    )

    return True, "အသုံးပြုသူ၏ Ban ကို ပယ်ဖျက်ပြီးပါပြီ။"
