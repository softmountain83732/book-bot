# app/api/routes/report_routes.py
"""User and listing reporting API endpoints with anti-abuse protections."""
from datetime import datetime, timedelta, timezone
import logging
from typing import Optional
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError

from app.api.deps import AuthContext, get_db, require_active_user
from app.services.audit_service import record_audit_event

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/reports", tags=["Reports"])

REPORT_REASONS = {
    "spam_buyer": "Spam / သံသယဖြစ်ဖွယ် ဝယ်သူ (Spam Buyer)",
    "suspicious_seller": "သံသယဖြစ်ဖွယ် ရောင်းသူ (Suspicious Seller)",
    "fake": "သတင်းအချက်အလက် မမှန်ကန်ခြင်း / Fake Listing",
    "scam": "လိမ်လည်မှု ကြိုးပမ်းခြင်း (Scam Attempt)",
    "harassment": "နှောင့်ယှက်ခြင်း / မလျော်ကန်သော အပြုအမူ",
    "wrong_major": "မေဂျာ/ပညာသင်နှစ် မှားယွင်းနေခြင်း",
    "spam": "ကြော်ငြာ/Spam ဖြစ်ခြင်း",
    "offensive": "မလျော်ကန်သော အကြောင်းအရာပါဝင်ခြင်း",
    "other": "အခြား အကြောင်းရင်း (Other)",
}

VALID_TARGET_TYPES = {"listing", "buyer", "seller", "user"}
HOURLY_REPORT_LIMIT = 5
DAILY_REPORT_LIMIT = 15


class SubmitReportRequest(BaseModel):
    book_id: Optional[str] = None
    target_user_id: Optional[int] = None
    purchase_request_id: Optional[str] = None
    target_type: str = Field(default="listing")
    category: Optional[str] = None
    reason: Optional[str] = None
    description: Optional[str] = None
    notes: Optional[str] = None


class SubmitReportResponse(BaseModel):
    success: bool
    report_id: Optional[str] = None
    message: str


@router.get("/categories")
async def get_report_categories():
    """Return available reporting categories."""
    return {
        "categories": [
            {"key": key, "label": label}
            for key, label in REPORT_REASONS.items()
            if key not in {"spam", "offensive"}
        ]
    }


@router.post("", response_model=SubmitReportResponse)
async def submit_book_report(
    body: SubmitReportRequest,
    auth: AuthContext = Depends(require_active_user),
    db: AsyncDatabase = Depends(get_db),
):
    """Submit a report for a listing, buyer, seller, or user (accessible to all active users)."""
    target_type = (body.target_type or "listing").strip().lower()
    if target_type not in VALID_TARGET_TYPES:
        raise HTTPException(status_code=400, detail="Report target type မမှန်ကန်ပါ။")

    raw_category = (body.category or body.reason or "").strip().lower()
    if not raw_category or raw_category not in REPORT_REASONS:
        raise HTTPException(status_code=400, detail="Report အကြောင်းအရာ အမျိုးအစားကို ရွေးချယ်ပေးပါ။")

    reason_label = REPORT_REASONS[raw_category]
    raw_desc = body.description if body.description is not None else body.notes
    clean_desc = (raw_desc or "").strip()
    if len(clean_desc) > 1000:
        raise HTTPException(status_code=400, detail="Report ဖော်ပြချက်သည် စာလုံး ၁၀၀၀ ထက် မကျော်ရပါ။")

    if target_type in {"buyer", "seller", "user"} and not clean_desc:
        raise HTTPException(status_code=400, detail="ဖြစ်ပွားသည့် အကြောင်းအရာကို အနည်းငယ် ရေးသားပေးပါ။")

    book_oid: Optional[ObjectId] = None
    book: Optional[dict] = None
    pr_oid: Optional[ObjectId] = None
    resolved_target_user_id: Optional[int] = body.target_user_id

    if body.book_id:
        try:
            book_oid = ObjectId(body.book_id)
        except (InvalidId, TypeError):
            raise HTTPException(status_code=400, detail="Invalid book ID")
        book = await db.books.find_one({"_id": book_oid})
        if not book:
            raise HTTPException(status_code=404, detail="Book not found")

    if body.purchase_request_id:
        try:
            pr_oid = ObjectId(body.purchase_request_id)
        except (InvalidId, TypeError):
            raise HTTPException(status_code=400, detail="Invalid purchase request ID")
        pr_doc = await db.purchase_requests.find_one({"_id": pr_oid})
        if not pr_doc:
            raise HTTPException(status_code=404, detail="Purchase request not found")
        if pr_doc.get("buyer_id") != auth.user_id and pr_doc.get("seller_id") != auth.user_id and not auth.is_admin:
            raise HTTPException(status_code=403, detail="Unauthorized purchase request reference")
        if book_oid is None and pr_doc.get("book_id"):
            book_oid = pr_doc["book_id"]
            book = await db.books.find_one({"_id": book_oid})
        if resolved_target_user_id is None:
            resolved_target_user_id = (
                pr_doc.get("buyer_id")
                if pr_doc.get("seller_id") == auth.user_id
                else pr_doc.get("seller_id")
            )

    if target_type == "listing":
        if book is None:
            raise HTTPException(status_code=400, detail="Listing report requires a valid book_id")
        if resolved_target_user_id is None:
            resolved_target_user_id = book.get("seller_id")
    else:
        if resolved_target_user_id is None and book is not None and target_type == "seller":
            resolved_target_user_id = book.get("seller_id")
        if resolved_target_user_id is None:
            raise HTTPException(status_code=400, detail="Report target user is required")
        target_user_doc = await db.users.find_one({"_id": resolved_target_user_id})
        if not target_user_doc:
            raise HTTPException(status_code=404, detail="Target user not found")

    # Prevent self-reporting
    if resolved_target_user_id == auth.user_id or (book is not None and target_type == "listing" and book.get("seller_id") == auth.user_id):
        raise HTTPException(status_code=400, detail="ကိုယ့်ကိုယ်ကိုယ် (သို့မဟုတ်) ကိုယ့်စာအုပ်ကို Report လုပ်၍ မရပါ။")

    now = datetime.now(timezone.utc)

    # Anti-abuse rate limiting
    hourly_count = await db.reports.count_documents({
        "reporter_id": auth.user_id,
        "created_at": {"$gte": now - timedelta(hours=1)},
    })
    if hourly_count >= HOURLY_REPORT_LIMIT:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="တစ်နာရီအတွင်း Report တင်သည့် အကြိမ်ရေ ပြည့်သွားပါပြီ။ ခဏနေမှ ပြန်ကြိုးစားပါ။",
        )

    daily_count = await db.reports.count_documents({
        "reporter_id": auth.user_id,
        "created_at": {"$gte": now - timedelta(days=1)},
    })
    if daily_count >= DAILY_REPORT_LIMIT:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="တစ်နေ့တာ Report တင်သည့် ကန့်သတ်ချက် ပြည့်သွားပါပြီ။",
        )

    # Duplicate open report check
    active_statuses = ["Open", "UnderReview"]
    if target_type == "listing" and book_oid is not None:
        existing = await db.reports.find_one({
            "reporter_id": auth.user_id,
            "book_id": book_oid,
            "status": {"$in": active_statuses},
        })
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="ဒီစာအုပ်အတွက် သင့် Report ကို Admin မှ စစ်ဆေးနေဆဲ ဖြစ်ပါသည်။",
            )
    else:
        existing = await db.reports.find_one({
            "reporter_id": auth.user_id,
            "target_user_id": resolved_target_user_id,
            "target_type": target_type,
            "status": {"$in": active_statuses},
        })
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="ဒီအသုံးပြုသူအတွက် သင့် Report ကို Admin မှ စစ်ဆေးနေဆဲ ဖြစ်ပါသည်။",
            )

    report_id = ObjectId()
    report_doc = {
        "_id": report_id,
        "target_type": target_type,
        "target_user_id": resolved_target_user_id,
        "book_id": book_oid,
        "purchase_request_id": pr_oid,
        "reporter_id": auth.user_id,
        "seller_id": book["seller_id"] if book else resolved_target_user_id,
        "category": raw_category,
        "reason": raw_category,
        "reason_label": reason_label,
        "description": clean_desc or None,
        "notes": clean_desc or None,
        "book_title_snapshot": (book.get("title") if book else None) or f"User #{resolved_target_user_id}",
        "status": "Open",
        "admin_notes": None,
        "resolved_by": None,
        "resolved_at": None,
        "created_at": now,
        "updated_at": now,
    }

    try:
        await db.reports.insert_one(report_doc)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="ဒီအကြောင်းအရာအတွက် သင့် Report ကို လက်ခံထားပြီး ဖြစ်ပါသည်။",
        )

    await record_audit_event(
        db,
        event_type="user_report_submitted",
        actor_id=auth.user_id,
        actor_role="user",
        book_id=book_oid,
        request_id=pr_oid,
        details={
            "report_id": str(report_id),
            "target_type": target_type,
            "target_user_id": resolved_target_user_id,
            "category": raw_category,
        },
    )

    return SubmitReportResponse(
        success=True,
        report_id=str(report_id),
        message="Report ကို လက်ခံရရှိပါသည်။ Admin အဖွဲ့မှ စစ်ဆေးပေးပါမည်။",
    )
