# app/api/routes/admin_routes.py
"""Admin system API endpoints: stats, users moderation, listings, pending queue, requests, reports, and audit logs."""
from datetime import datetime, timezone
from html import escape
import logging
import re
from typing import Any, Dict, List, Optional
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from pymongo.asynchronous.database import AsyncDatabase
from telegram import Bot
from telegram.constants import ParseMode
from telegram.error import TelegramError

from app.api.deps import AuthContext, get_db, require_admin
from app.api.schemas.book_schemas import BookDetailResponse, BookListResponse
from app.config import settings
from app.services.audit_service import record_audit_event
from app.services.channel_service import publish_book_to_channel, update_book_channel
from app.services.moderation_service import ban_user, is_user_banned, unban_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/admin", tags=["Admin"])


# ---------------------------------------------------------------------------
# Response & Request Schemas
# ---------------------------------------------------------------------------


class RecentActivityItem(BaseModel):
    id: str
    event_type: str
    actor_id: Optional[int] = None
    actor_role: str
    book_id: Optional[str] = None
    details: Dict[str, Any] = {}
    created_at: datetime


class AdminStatsResponse(BaseModel):
    total_users: int
    active_users: int = 0
    banned_users: int = 0
    total_books: int
    available_books: int
    pending_books: int
    pending_approval_books: int = 0
    sold_books: int
    cancelled_books: int
    delisted_books: int
    rejected_books: int = 0
    total_purchase_requests: int = 0
    pending_requests: int
    total_favorites: int = 0
    open_reports: int
    under_review_reports: int = 0
    recent_activity: List[RecentActivityItem] = []


class AdminListingActionRequest(BaseModel):
    action: str  # "hide" or "unhide"
    reason: Optional[str] = None


class ForceReopenRequest(BaseModel):
    reason: str
    release_active_request: bool = False


class RejectListingRequest(BaseModel):
    reason: str


class BanUserRequest(BaseModel):
    reason: str
    duration_hours: Optional[int] = None


class UnbanUserRequest(BaseModel):
    reason: Optional[str] = None


class ResolveReportRequest(BaseModel):
    resolution: str  # "UnderReview", "Resolved", or "Dismissed"
    admin_notes: Optional[str] = None


class AdminUserItem(BaseModel):
    user_id: int
    username: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    is_admin: bool = False
    is_banned: bool = False
    ban_type: Optional[str] = None
    ban_reason: Optional[str] = None
    ban_expires_at: Optional[datetime] = None
    listings_count: int = 0
    purchases_count: int = 0
    reports_against_count: int = 0
    created_at: Optional[datetime] = None


class AdminUsersPage(BaseModel):
    items: List[AdminUserItem]
    total: int
    page: int
    page_size: int
    has_next: bool


class AdminUserDetailResponse(AdminUserItem):
    listings: List[BookListResponse] = []
    purchase_requests: List[Dict[str, Any]] = []
    reports: List[Dict[str, Any]] = []


class PendingListingItem(BookDetailResponse):
    seller_username: Optional[str] = None
    seller_name: Optional[str] = None


class PendingListingsPage(BaseModel):
    items: List[PendingListingItem]
    total: int
    page: int
    page_size: int
    has_next: bool


class ReportItem(BaseModel):
    id: str
    target_type: str = "listing"
    target_user_id: Optional[int] = None
    target_username: Optional[str] = None
    book_id: str
    book_title: str
    reporter_id: int
    reporter_username: Optional[str] = None
    seller_id: int
    category: str = ""
    reason: str
    reason_label: str
    description: Optional[str] = None
    admin_notes: Optional[str] = None
    status: str
    resolved_by: Optional[int] = None
    created_at: datetime
    updated_at: Optional[datetime] = None


class ReportsListPage(BaseModel):
    items: List[ReportItem]
    total: int
    page: int
    page_size: int
    has_next: bool


class AdminPurchaseRequestItem(BaseModel):
    id: str
    book_id: str
    book_title: str
    book_status: Optional[str] = None
    buyer_id: int
    buyer_username: Optional[str] = None
    seller_id: int
    seller_username: Optional[str] = None
    status: str
    created_at: datetime
    updated_at: Optional[datetime] = None


class AdminPurchaseRequestsPage(BaseModel):
    items: List[AdminPurchaseRequestItem]
    total: int
    page: int
    page_size: int
    has_next: bool


class AuditLogItem(BaseModel):
    id: str
    event_type: str
    actor_id: Optional[int] = None
    actor_role: str
    book_id: Optional[str] = None
    purchase_request_id: Optional[str] = None
    details: Dict[str, Any] = {}
    created_at: datetime


class AuditLogsPage(BaseModel):
    items: List[AuditLogItem]
    total: int
    page: int
    page_size: int
    has_next: bool


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def _load_users_map(db: AsyncDatabase, user_ids: List[int]) -> Dict[int, Dict[str, Any]]:
    clean_ids = list({uid for uid in user_ids if isinstance(uid, int)})
    if not clean_ids:
        return {}
    result: Dict[int, Dict[str, Any]] = {}
    cursor = db.users.find({"_id": {"$in": clean_ids}})
    async for u in cursor:
        result[u["_id"]] = u
    return result


def _display_name(user_doc: Optional[Dict[str, Any]]) -> Optional[str]:
    if not user_doc:
        return None
    parts = [user_doc.get("first_name"), user_doc.get("last_name")]
    joined = " ".join(str(p).strip() for p in parts if p).strip()
    return joined or None


# ---------------------------------------------------------------------------
# Overview Stats
# ---------------------------------------------------------------------------


@router.get("/stats", response_model=AdminStatsResponse)
async def get_admin_dashboard_stats(
    auth: AuthContext = Depends(require_admin),
    db: AsyncDatabase = Depends(get_db),
):
    """Retrieve full live marketplace overview statistics from MongoDB."""
    now = datetime.now(timezone.utc)
    total_users = await db.users.count_documents({})
    banned_users = await db.users.count_documents({
        "is_banned": True,
        "$or": [
            {"ban_expires_at": None},
            {"ban_expires_at": {"$exists": False}},
            {"ban_expires_at": {"$gt": now}},
        ],
    })
    active_users = max(0, total_users - banned_users)

    total_books = await db.books.count_documents({"status": {"$ne": "Deleted"}})

    pipeline = [
        {"$group": {"_id": "$status", "count": {"$sum": 1}}},
    ]
    cursor = await db.books.aggregate(pipeline)
    counts: Dict[str, int] = {}
    async for row in cursor:
        counts[row["_id"]] = row["count"]

    total_purchase_requests = await db.purchase_requests.count_documents({})
    pending_requests = await db.purchase_requests.count_documents({"status": "Pending"})
    total_favorites = await db.favorites.count_documents({})
    open_reports = await db.reports.count_documents({"status": "Open"})
    under_review_reports = await db.reports.count_documents({"status": "UnderReview"})

    recent_activity: List[RecentActivityItem] = []
    audit_cursor = db.audit_logs.find({}).sort("created_at", -1).limit(10)
    async for entry in audit_cursor:
        recent_activity.append(
            RecentActivityItem(
                id=str(entry["_id"]),
                event_type=entry.get("event_type", "unknown"),
                actor_id=entry.get("actor_id"),
                actor_role=entry.get("actor_role", "system"),
                book_id=str(entry["book_id"]) if entry.get("book_id") else None,
                details=entry.get("details") or {},
                created_at=entry.get("created_at", now),
            )
        )

    return AdminStatsResponse(
        total_users=total_users,
        active_users=active_users,
        banned_users=banned_users,
        total_books=total_books,
        available_books=counts.get("Available", 0),
        pending_books=counts.get("Pending", 0),
        pending_approval_books=counts.get("PendingApproval", 0),
        sold_books=counts.get("Sold", 0),
        cancelled_books=counts.get("Cancelled", 0),
        delisted_books=counts.get("Delisted", 0),
        rejected_books=counts.get("Rejected", 0),
        total_purchase_requests=total_purchase_requests,
        pending_requests=pending_requests,
        total_favorites=total_favorites,
        open_reports=open_reports,
        under_review_reports=under_review_reports,
        recent_activity=recent_activity,
    )


# ---------------------------------------------------------------------------
# User Management & Moderation
# ---------------------------------------------------------------------------


@router.get("/users", response_model=AdminUsersPage)
async def list_admin_users(
    search: Optional[str] = Query(None),
    filter_status: str = Query("all", alias="status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50),
    auth: AuthContext = Depends(require_admin),
    db: AsyncDatabase = Depends(get_db),
):
    """List registered marketplace users with moderation state and activity counts."""
    now = datetime.now(timezone.utc)
    clauses: List[Dict[str, Any]] = []

    if filter_status == "banned":
        clauses.append({
            "is_banned": True,
            "$or": [
                {"ban_expires_at": None},
                {"ban_expires_at": {"$exists": False}},
                {"ban_expires_at": {"$gt": now}},
            ],
        })
    elif filter_status == "active":
        clauses.append({
            "$or": [
                {"is_banned": {"$ne": True}},
                {"ban_expires_at": {"$lte": now}},
            ]
        })

    if search and search.strip():
        s = search.strip()
        clean_s = s.lstrip("@")
        escaped = re.escape(clean_s)
        search_or: List[Dict[str, Any]] = [
            {"username": {"$regex": escaped, "$options": "i"}},
            {"first_name": {"$regex": escaped, "$options": "i"}},
            {"last_name": {"$regex": escaped, "$options": "i"}},
        ]
        if s.isdigit():
            search_or.append({"_id": int(s)})
        clauses.append({"$or": search_or})

    query: Dict[str, Any] = {"$and": clauses} if clauses else {}
    skip = (page - 1) * page_size
    total = await db.users.count_documents(query)
    cursor = db.users.find(query).sort("created_at", -1).skip(skip).limit(page_size)

    raw_users = []
    user_ids: List[int] = []
    async for u in cursor:
        raw_users.append(u)
        if isinstance(u.get("_id"), int):
            user_ids.append(u["_id"])

    # Aggregate counts per user for the current page
    listings_map: Dict[int, int] = {}
    purchases_map: Dict[int, int] = {}
    reports_map: Dict[int, int] = {}
    if user_ids:
        l_cur = await db.books.aggregate([
            {"$match": {"seller_id": {"$in": user_ids}, "status": {"$ne": "Deleted"}}},
            {"$group": {"_id": "$seller_id", "count": {"$sum": 1}}},
        ])
        async for row in l_cur:
            listings_map[row["_id"]] = row["count"]

        p_cur = await db.purchase_requests.aggregate([
            {"$match": {"buyer_id": {"$in": user_ids}}},
            {"$group": {"_id": "$buyer_id", "count": {"$sum": 1}}},
        ])
        async for row in p_cur:
            purchases_map[row["_id"]] = row["count"]

        r_cur = await db.reports.aggregate([
            {"$match": {"$or": [{"target_user_id": {"$in": user_ids}}, {"seller_id": {"$in": user_ids}}]}},
            {"$group": {"_id": {"$ifNull": ["$target_user_id", "$seller_id"]}, "count": {"$sum": 1}}},
        ])
        async for row in r_cur:
            reports_map[row["_id"]] = row["count"]

    items = []
    for u in raw_users:
        uid = u["_id"]
        banned, ban_info = is_user_banned(u, now=now)
        items.append(
            AdminUserItem(
                user_id=uid,
                username=u.get("username"),
                first_name=u.get("first_name"),
                last_name=u.get("last_name"),
                is_admin=uid in settings.admin_telegram_ids,
                is_banned=banned,
                ban_type=ban_info.get("ban_type") if ban_info else None,
                ban_reason=ban_info.get("ban_reason") if ban_info else None,
                ban_expires_at=ban_info.get("ban_expires_at") if ban_info else None,
                listings_count=listings_map.get(uid, 0),
                purchases_count=purchases_map.get(uid, 0),
                reports_against_count=reports_map.get(uid, 0),
                created_at=u.get("created_at"),
            )
        )

    return AdminUsersPage(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        has_next=(skip + page_size) < total,
    )


@router.get("/users/{user_id}", response_model=AdminUserDetailResponse)
async def get_admin_user_detail(
    user_id: int,
    auth: AuthContext = Depends(require_admin),
    db: AsyncDatabase = Depends(get_db),
):
    """Inspect a user's details, listings, purchase activity, and reports."""
    u = await db.users.find_one({"_id": user_id})
    if not u:
        raise HTTPException(status_code=404, detail="User not found")

    banned, ban_info = is_user_banned(u)

    listings = []
    l_cur = db.books.find({"seller_id": user_id}).sort("created_at", -1).limit(20)
    async for doc in l_cur:
        listings.append(BookListResponse.model_validate(doc))

    purchases = []
    p_cur = db.purchase_requests.find({"buyer_id": user_id}).sort("created_at", -1).limit(20)
    async for req in p_cur:
        purchases.append({
            "id": str(req["_id"]),
            "book_id": str(req["book_id"]),
            "seller_id": req.get("seller_id"),
            "status": req.get("status"),
            "created_at": req.get("created_at"),
        })

    reports = []
    r_cur = db.reports.find({
        "$or": [{"target_user_id": user_id}, {"seller_id": user_id}, {"reporter_id": user_id}]
    }).sort("created_at", -1).limit(20)
    async for rep in r_cur:
        reports.append({
            "id": str(rep["_id"]),
            "target_type": rep.get("target_type", "listing"),
            "target_user_id": rep.get("target_user_id") or rep.get("seller_id"),
            "reporter_id": rep.get("reporter_id"),
            "book_title": rep.get("book_title_snapshot"),
            "reason_label": rep.get("reason_label"),
            "description": rep.get("description") or rep.get("notes"),
            "status": rep.get("status", "Open"),
            "created_at": rep.get("created_at"),
        })

    listings_count = await db.books.count_documents({"seller_id": user_id, "status": {"$ne": "Deleted"}})
    purchases_count = await db.purchase_requests.count_documents({"buyer_id": user_id})
    reports_against = await db.reports.count_documents({"$or": [{"target_user_id": user_id}, {"seller_id": user_id}]})

    return AdminUserDetailResponse(
        user_id=user_id,
        username=u.get("username"),
        first_name=u.get("first_name"),
        last_name=u.get("last_name"),
        is_admin=user_id in settings.admin_telegram_ids,
        is_banned=banned,
        ban_type=ban_info.get("ban_type") if ban_info else None,
        ban_reason=ban_info.get("ban_reason") if ban_info else None,
        ban_expires_at=ban_info.get("ban_expires_at") if ban_info else None,
        listings_count=listings_count,
        purchases_count=purchases_count,
        reports_against_count=reports_against,
        created_at=u.get("created_at"),
        listings=listings,
        purchase_requests=purchases,
        reports=reports,
    )


@router.post("/users/{user_id}/ban")
async def admin_ban_user(
    user_id: int,
    body: BanUserRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncDatabase = Depends(get_db),
):
    """Temporarily or permanently ban a user."""
    success, message, _ = await ban_user(
        db,
        admin_id=auth.user_id,
        target_user_id=user_id,
        reason=body.reason,
        duration_hours=body.duration_hours,
    )
    if not success:
        raise HTTPException(status_code=400, detail=message)
    return {"success": True, "message": message}


@router.post("/users/{user_id}/unban")
async def admin_unban_user(
    user_id: int,
    body: UnbanUserRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncDatabase = Depends(get_db),
):
    """Unban a previously banned user."""
    success, message = await unban_user(
        db,
        admin_id=auth.user_id,
        target_user_id=user_id,
        reason=body.reason,
    )
    if not success:
        raise HTTPException(status_code=400, detail=message)
    return {"success": True, "message": message}


# ---------------------------------------------------------------------------
# Books Moderation & Force Reopen
# ---------------------------------------------------------------------------


@router.get("/books")
async def list_admin_books(
    status_filter: Optional[str] = Query(None, alias="status"),
    search: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50),
    auth: AuthContext = Depends(require_admin),
    db: AsyncDatabase = Depends(get_db),
):
    """List all listings (including delisted/cancelled/hidden) for moderation."""
    query: Dict[str, Any] = {}
    if status_filter and status_filter != "all":
        if status_filter == "hidden":
            query["admin_hidden"] = True
        else:
            query["status"] = status_filter

    if search and search.strip():
        escaped = re.escape(search.strip())
        or_clauses: List[Dict[str, Any]] = [{"title": {"$regex": escaped, "$options": "i"}}]
        if search.strip().isdigit():
            or_clauses.append({"seller_id": int(search.strip())})
        query["$or"] = or_clauses

    skip = (page - 1) * page_size
    total = await db.books.count_documents(query)
    cursor = db.books.find(query).sort("created_at", -1).skip(skip).limit(page_size)

    items = []
    async for doc in cursor:
        items.append(BookDetailResponse.model_validate(doc))

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "has_next": (skip + page_size) < total,
    }


@router.get("/books/{book_id}")
async def get_admin_book_detail(
    book_id: str,
    auth: AuthContext = Depends(require_admin),
    db: AsyncDatabase = Depends(get_db),
):
    """Inspect full book listing details and related purchase requests."""
    try:
        oid = ObjectId(book_id)
    except (InvalidId, TypeError):
        raise HTTPException(status_code=400, detail="Invalid book ID")

    book = await db.books.find_one({"_id": oid})
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")

    seller_doc = await db.users.find_one({"_id": book.get("seller_id")}) if book.get("seller_id") else None
    pr_list = []
    buyer_ids: List[int] = []
    pr_cursor = db.purchase_requests.find({"book_id": oid}).sort("created_at", -1).limit(20)
    raw_prs = []
    async for req in pr_cursor:
        raw_prs.append(req)
        if isinstance(req.get("buyer_id"), int):
            buyer_ids.append(req["buyer_id"])

    buyers_map = await _load_users_map(db, buyer_ids)
    for req in raw_prs:
        bid = req.get("buyer_id")
        pr_list.append({
            "id": str(req["_id"]),
            "buyer_id": bid,
            "buyer_username": buyers_map.get(bid, {}).get("username") if bid else None,
            "status": req.get("status"),
            "created_at": req.get("created_at"),
        })

    return {
        "book": BookDetailResponse.model_validate(book),
        "seller_username": (seller_doc or {}).get("username") or book.get("seller_username"),
        "seller_name": _display_name(seller_doc),
        "purchase_requests": pr_list,
    }


@router.post("/books/{book_id}/action")
async def moderate_book(
    book_id: str,
    body: AdminListingActionRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncDatabase = Depends(get_db),
):
    """Admin moderation: hide or unhide listings."""
    try:
        oid = ObjectId(book_id)
    except (InvalidId, TypeError):
        raise HTTPException(status_code=400, detail="Invalid book ID")

    book = await db.books.find_one({"_id": oid})
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")

    now = datetime.now(timezone.utc)
    bot = Bot(token=settings.bot_token)
    action = body.action.lower()

    if action == "hide":
        await db.books.update_one(
            {"_id": oid},
            {"$set": {"admin_hidden": True, "updated_at": now}},
        )
        if book.get("channel_message_id"):
            try:
                await update_book_channel(bot, {**book, "admin_hidden": True, "status": "Cancelled"}, status="Cancelled")
            except Exception:
                logger.exception("Failed to update channel post on admin hide")

        await record_audit_event(
            db,
            event_type="admin_hide_book",
            actor_id=auth.user_id,
            actor_role="admin",
            book_id=oid,
            details={"reason": body.reason, "from_hidden": bool(book.get("admin_hidden")), "to_hidden": True},
        )
        return {"success": True, "message": "စာအုပ်ကို Admin မှ ဖုံးကွယ် (Hide) လိုက်ပါပြီ။"}

    elif action == "unhide":
        await db.books.update_one(
            {"_id": oid},
            {"$set": {"admin_hidden": False, "updated_at": now}},
        )
        if book.get("channel_message_id"):
            try:
                await update_book_channel(bot, {**book, "admin_hidden": False, "status": book.get("status", "Available")})
            except Exception:
                logger.exception("Failed to update channel post on admin unhide")

        await record_audit_event(
            db,
            event_type="admin_unhide_book",
            actor_id=auth.user_id,
            actor_role="admin",
            book_id=oid,
            details={"reason": body.reason, "from_hidden": bool(book.get("admin_hidden")), "to_hidden": False},
        )
        return {"success": True, "message": "စာအုပ်ကို ပြန်လည် ဖော်ပြလိုက်ပါပြီ။"}

    else:
        raise HTTPException(status_code=400, detail="Unsupported moderation action")


@router.post("/books/{book_id}/reopen")
async def force_reopen_book(
    book_id: str,
    body: ForceReopenRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncDatabase = Depends(get_db),
):
    """Controlled admin action to restore an inactive/pending/delisted/cancelled listing to Available."""
    clean_reason = (body.reason or "").strip()
    if len(clean_reason) < 3 or len(clean_reason) > 500:
        raise HTTPException(status_code=400, detail="ပြန်ဖွင့်ရသည့် အကြောင်းရင်း (အနည်းဆုံး ၃ လုံး) ထည့်သွင်းပေးပါ။")

    try:
        oid = ObjectId(book_id)
    except (InvalidId, TypeError):
        raise HTTPException(status_code=400, detail="Invalid book ID")

    book = await db.books.find_one({"_id": oid})
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")

    current_status = book.get("status", "")
    if current_status == "Deleted":
        raise HTTPException(status_code=400, detail="အပြီးတိုင် ဖျက်ထားသော (Deleted) စာအုပ်ကို ပြန်ဖွင့်၍ မရပါ။")
    if current_status == "Sold":
        raise HTTPException(status_code=400, detail="ရောင်းထွက်ပြီးသား (Sold) စာအုပ်ကို အလိုအလျောက် ပြန်ဖွင့်၍ မရပါ။")
    if current_status == "Available" and not book.get("admin_hidden"):
        raise HTTPException(status_code=400, detail="ဤစာအုပ်သည် Available ဖြစ်နေပြီးသား ဖြစ်ပါသည်။")

    active_pending_count = await db.purchase_requests.count_documents({"book_id": oid, "status": "Pending"})
    if active_pending_count > 0 and not body.release_active_request:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"လက်ရှိ Pending Purchase Request ({active_pending_count}) ခု ရှိနေပါသည်။ ၎င်း Request များကို ပိတ်ပြီး ပြန်ဖွင့်ရန် release_active_request ကို အတည်ပြုပေးပါ။",
        )

    now = datetime.now(timezone.utc)
    released_count = 0
    if active_pending_count > 0 and body.release_active_request:
        res_pr = await db.purchase_requests.update_many(
            {"book_id": oid, "status": "Pending"},
            {
                "$set": {
                    "status": "ReleasedByAdmin",
                    "admin_resolution": "force_reopen",
                    "admin_reason": clean_reason,
                    "admin_resolved_by": auth.user_id,
                    "admin_resolved_at": now,
                    "updated_at": now,
                }
            },
        )
        released_count = res_pr.modified_count

    update_res = await db.books.update_one(
        {"_id": oid, "status": {"$nin": ["Deleted", "Sold"]}},
        {
            "$set": {
                "status": "Available",
                "admin_hidden": False,
                "current_buyer_id": None,
                "previous_status_before_reopen": current_status,
                "reopened_at": now,
                "reopened_by": auth.user_id,
                "reopen_reason": clean_reason,
                "updated_at": now,
            }
        },
    )
    if update_res.modified_count != 1:
        raise HTTPException(status_code=409, detail="Listing state changed concurrently; please refresh.")

    updated_book = await db.books.find_one({"_id": oid})
    if updated_book and updated_book.get("channel_message_id"):
        bot = Bot(token=settings.bot_token)
        try:
            await update_book_channel(bot, updated_book, status="Available")
        except Exception:
            logger.exception("Failed to sync channel post after force-reopen for book %s", book_id)

    await record_audit_event(
        db,
        event_type="admin_force_reopen_book",
        actor_id=auth.user_id,
        actor_role="admin",
        book_id=oid,
        details={
            "title": book.get("title"),
            "from_status": current_status,
            "to_status": "Available",
            "reason": clean_reason,
            "released_pending_requests": released_count,
        },
    )

    return {
        "success": True,
        "message": "စာအုပ်ကို Marketplace သို့ အောင်မြင်စွာ ပြန်လည်ဖွင့်လှစ်ပြီးပါပြီ။",
        "released_requests": released_count,
    }


# ---------------------------------------------------------------------------
# Pending Listing Management (Approval Queue + Active Pending Transactions)
# ---------------------------------------------------------------------------


@router.get("/pending-listings", response_model=PendingListingsPage)
async def list_pending_listings(
    kind: str = Query("all"),  # "all", "approval", "transaction"
    search: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50),
    auth: AuthContext = Depends(require_admin),
    db: AsyncDatabase = Depends(get_db),
):
    """List pending-approval submissions and pending-transaction listings."""
    if kind == "approval":
        statuses = ["PendingApproval"]
    elif kind == "transaction":
        statuses = ["Pending"]
    else:
        statuses = ["PendingApproval", "Pending"]

    query: Dict[str, Any] = {"status": {"$in": statuses}}
    if search and search.strip():
        escaped = re.escape(search.strip())
        or_clauses: List[Dict[str, Any]] = [{"title": {"$regex": escaped, "$options": "i"}}]
        if search.strip().isdigit():
            or_clauses.append({"seller_id": int(search.strip())})
        query["$or"] = or_clauses

    skip = (page - 1) * page_size
    total = await db.books.count_documents(query)
    cursor = db.books.find(query).sort("created_at", -1).skip(skip).limit(page_size)

    raw_docs = []
    seller_ids: List[int] = []
    async for doc in cursor:
        raw_docs.append(doc)
        if isinstance(doc.get("seller_id"), int):
            seller_ids.append(doc["seller_id"])

    users_map = await _load_users_map(db, seller_ids)
    items: List[PendingListingItem] = []
    for doc in raw_docs:
        sid = doc.get("seller_id")
        s_user = users_map.get(sid) if isinstance(sid, int) else None
        doc_copy = dict(doc)
        doc_copy["seller_username"] = (s_user or {}).get("username") or doc.get("seller_username")
        doc_copy["seller_name"] = _display_name(s_user)
        items.append(PendingListingItem.model_validate(doc_copy))

    return PendingListingsPage(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        has_next=(skip + page_size) < total,
    )


@router.post("/pending-listings/{book_id}/approve")
async def approve_pending_listing(
    book_id: str,
    auth: AuthContext = Depends(require_admin),
    db: AsyncDatabase = Depends(get_db),
):
    """Approve a PendingApproval listing, make it Available, and publish to Telegram Channel."""
    try:
        oid = ObjectId(book_id)
    except (InvalidId, TypeError):
        raise HTTPException(status_code=400, detail="Invalid book ID")

    now = datetime.now(timezone.utc)
    updated_book = await db.books.find_one_and_update(
        {"_id": oid, "status": "PendingApproval"},
        {
            "$set": {
                "status": "Available",
                "admin_hidden": False,
                "approved_by": auth.user_id,
                "approved_at": now,
                "updated_at": now,
            }
        },
        return_document=True,
    )
    if not updated_book:
        existing = await db.books.find_one({"_id": oid})
        if not existing:
            raise HTTPException(status_code=404, detail="Book not found")
        raise HTTPException(status_code=400, detail=f"Listing status is '{existing.get('status')}', not PendingApproval")

    bot = Bot(token=settings.bot_token)
    if not updated_book.get("channel_message_id"):
        await publish_book_to_channel(db, bot, updated_book)

    seller_id = updated_book.get("seller_id")
    if isinstance(seller_id, int):
        try:
            await bot.send_message(
                chat_id=seller_id,
                text=f"✅ သင်တင်ထားသော စာအုပ် <b>{escape(str(updated_book.get('title', 'Untitled')))}</b> ကို Admin မှ အတည်ပြုပြီး Marketplace တွင် ဖော်ပြလိုက်ပါပြီ။",
                parse_mode=ParseMode.HTML,
            )
        except TelegramError:
            logger.warning("Could not notify seller %s of approval", seller_id)

    await record_audit_event(
        db,
        event_type="admin_approve_listing",
        actor_id=auth.user_id,
        actor_role="admin",
        book_id=oid,
        details={
            "title": updated_book.get("title"),
            "from_status": "PendingApproval",
            "to_status": "Available",
        },
    )

    return {"success": True, "message": "စာအုပ်ကို အတည်ပြုပြီး Channel နှင့် Browse တွင် ဖော်ပြလိုက်ပါပြီ။"}


@router.post("/pending-listings/{book_id}/reject")
async def reject_pending_listing(
    book_id: str,
    body: RejectListingRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncDatabase = Depends(get_db),
):
    """Reject a PendingApproval listing with a reason without deleting the record."""
    clean_reason = (body.reason or "").strip()
    if len(clean_reason) < 3 or len(clean_reason) > 500:
        raise HTTPException(status_code=400, detail="ငြင်းပယ်ရသည့် အကြောင်းရင်း (အနည်းဆုံး ၃ လုံး) ထည့်သွင်းပေးပါ။")

    try:
        oid = ObjectId(book_id)
    except (InvalidId, TypeError):
        raise HTTPException(status_code=400, detail="Invalid book ID")

    now = datetime.now(timezone.utc)
    updated_book = await db.books.find_one_and_update(
        {"_id": oid, "status": "PendingApproval"},
        {
            "$set": {
                "status": "Rejected",
                "rejection_reason": clean_reason,
                "rejected_by": auth.user_id,
                "rejected_at": now,
                "updated_at": now,
            }
        },
        return_document=True,
    )
    if not updated_book:
        existing = await db.books.find_one({"_id": oid})
        if not existing:
            raise HTTPException(status_code=404, detail="Book not found")
        raise HTTPException(status_code=400, detail=f"Listing status is '{existing.get('status')}', not PendingApproval")

    seller_id = updated_book.get("seller_id")
    if isinstance(seller_id, int):
        bot = Bot(token=settings.bot_token)
        try:
            await bot.send_message(
                chat_id=seller_id,
                text=(
                    f"❌ သင်တင်ထားသော စာအုပ် <b>{escape(str(updated_book.get('title', 'Untitled')))}</b> ကို Admin မှ ငြင်းပယ်လိုက်ပါသည်။\n\n"
                    f"📝 အကြောင်းရင်း: {escape(clean_reason)}"
                ),
                parse_mode=ParseMode.HTML,
            )
        except TelegramError:
            logger.warning("Could not notify seller %s of rejection", seller_id)

    await record_audit_event(
        db,
        event_type="admin_reject_listing",
        actor_id=auth.user_id,
        actor_role="admin",
        book_id=oid,
        details={
            "title": updated_book.get("title"),
            "from_status": "PendingApproval",
            "to_status": "Rejected",
            "reason": clean_reason,
        },
    )

    return {"success": True, "message": "စာအုပ်ကို ငြင်းပယ်ပြီး မှတ်တမ်းတင်ထားပါပြီ။"}


# ---------------------------------------------------------------------------
# Purchase Requests Management
# ---------------------------------------------------------------------------


@router.get("/purchase-requests", response_model=AdminPurchaseRequestsPage)
async def list_admin_purchase_requests(
    status_filter: str = Query("all", alias="status"),
    search: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50),
    auth: AuthContext = Depends(require_admin),
    db: AsyncDatabase = Depends(get_db),
):
    """List purchase requests with buyer, seller, and book details."""
    query: Dict[str, Any] = {}
    if status_filter and status_filter != "all":
        query["status"] = status_filter

    if search and search.strip():
        s = search.strip()
        if s.isdigit():
            num = int(s)
            query["$or"] = [{"buyer_id": num}, {"seller_id": num}]
        else:
            escaped = re.escape(s.lstrip("@"))
            matching_books = []
            async for b in db.books.find({"title": {"$regex": escaped, "$options": "i"}}, {"_id": 1}).limit(50):
                matching_books.append(b["_id"])
            matching_users = []
            async for u in db.users.find({"username": {"$regex": escaped, "$options": "i"}}, {"_id": 1}).limit(50):
                matching_users.append(u["_id"])
            or_clauses: List[Dict[str, Any]] = []
            if matching_books:
                or_clauses.append({"book_id": {"$in": matching_books}})
            if matching_users:
                or_clauses.append({"buyer_id": {"$in": matching_users}})
                or_clauses.append({"seller_id": {"$in": matching_users}})
            query["$or"] = or_clauses or [{"_id": None}]

    skip = (page - 1) * page_size
    total = await db.purchase_requests.count_documents(query)
    cursor = db.purchase_requests.find(query).sort("created_at", -1).skip(skip).limit(page_size)

    raw_reqs = []
    book_ids = []
    user_ids: List[int] = []
    async for req in cursor:
        raw_reqs.append(req)
        if req.get("book_id"):
            book_ids.append(req["book_id"])
        if isinstance(req.get("buyer_id"), int):
            user_ids.append(req["buyer_id"])
        if isinstance(req.get("seller_id"), int):
            user_ids.append(req["seller_id"])

    books_map: Dict[Any, dict] = {}
    if book_ids:
        async for b in db.books.find({"_id": {"$in": book_ids}}, {"title": 1, "status": 1}):
            books_map[b["_id"]] = b
    users_map = await _load_users_map(db, user_ids)

    items = []
    for req in raw_reqs:
        b = books_map.get(req.get("book_id"), {})
        bid = req.get("buyer_id")
        sid = req.get("seller_id")
        items.append(
            AdminPurchaseRequestItem(
                id=str(req["_id"]),
                book_id=str(req["book_id"]),
                book_title=b.get("title", "Unknown book"),
                book_status=b.get("status"),
                buyer_id=bid or 0,
                buyer_username=users_map.get(bid, {}).get("username") if bid else None,
                seller_id=sid or 0,
                seller_username=users_map.get(sid, {}).get("username") if sid else None,
                status=req.get("status", "Pending"),
                created_at=req.get("created_at", datetime.now(timezone.utc)),
                updated_at=req.get("updated_at"),
            )
        )

    return AdminPurchaseRequestsPage(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        has_next=(skip + page_size) < total,
    )


# ---------------------------------------------------------------------------
# Report Management
# ---------------------------------------------------------------------------


@router.get("/reports", response_model=ReportsListPage)
async def list_reports(
    filter_status: str = Query("Open", alias="status"),
    category: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50),
    auth: AuthContext = Depends(require_admin),
    db: AsyncDatabase = Depends(get_db),
):
    """List reports with filtering by status, category, and reporter/target user."""
    query: Dict[str, Any] = {}
    if filter_status and filter_status != "all":
        query["status"] = filter_status

    if category and category != "all":
        query["$or"] = [{"category": category}, {"reason": category}]

    if search and search.strip():
        s = search.strip()
        or_clauses: List[Dict[str, Any]] = [
            {"book_title_snapshot": {"$regex": re.escape(s), "$options": "i"}},
        ]
        if s.isdigit():
            uid = int(s)
            or_clauses.extend([
                {"reporter_id": uid},
                {"target_user_id": uid},
                {"seller_id": uid},
            ])
        else:
            escaped = re.escape(s.lstrip("@"))
            matched_ids = []
            async for u in db.users.find({"username": {"$regex": escaped, "$options": "i"}}, {"_id": 1}).limit(50):
                matched_ids.append(u["_id"])
            if matched_ids:
                or_clauses.extend([
                    {"reporter_id": {"$in": matched_ids}},
                    {"target_user_id": {"$in": matched_ids}},
                    {"seller_id": {"$in": matched_ids}},
                ])
        if "$or" in query:
            query = {"$and": [{"$or": query["$or"]}, {"$or": or_clauses}], **{k: v for k, v in query.items() if k != "$or"}}
        else:
            query["$or"] = or_clauses

    skip = (page - 1) * page_size
    total = await db.reports.count_documents(query)
    cursor = db.reports.find(query).sort("created_at", -1).skip(skip).limit(page_size)

    raw_docs = []
    user_ids: List[int] = []
    async for doc in cursor:
        raw_docs.append(doc)
        for key in ("reporter_id", "target_user_id", "seller_id"):
            if isinstance(doc.get(key), int):
                user_ids.append(doc[key])

    users_map = await _load_users_map(db, user_ids)

    items = []
    for doc in raw_docs:
        rep_id = doc.get("reporter_id", 0)
        target_uid = doc.get("target_user_id") if doc.get("target_user_id") is not None else doc.get("seller_id")
        cat = doc.get("category") or doc.get("reason") or "N/A"
        items.append(
            ReportItem(
                id=str(doc["_id"]),
                target_type=doc.get("target_type", "listing"),
                target_user_id=target_uid,
                target_username=users_map.get(target_uid, {}).get("username") if target_uid else None,
                book_id=str(doc["book_id"]) if doc.get("book_id") else "",
                book_title=doc.get("book_title_snapshot", "Unknown listing"),
                reporter_id=rep_id,
                reporter_username=users_map.get(rep_id, {}).get("username") if rep_id else None,
                seller_id=doc.get("seller_id") or 0,
                category=cat,
                reason=doc.get("reason", cat),
                reason_label=doc.get("reason_label", cat),
                description=doc.get("description") or doc.get("notes"),
                admin_notes=doc.get("admin_notes"),
                status=doc.get("status", "Open"),
                resolved_by=doc.get("resolved_by"),
                created_at=doc.get("created_at", datetime.now(timezone.utc)),
                updated_at=doc.get("updated_at"),
            )
        )

    return ReportsListPage(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        has_next=(skip + page_size) < total,
    )


@router.post("/reports/{report_id}/resolve")
async def resolve_report(
    report_id: str,
    body: ResolveReportRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncDatabase = Depends(get_db),
):
    """Transition an open/under-review report to UnderReview, Resolved, or Dismissed."""
    allowed_resolutions = {"UnderReview", "Resolved", "Dismissed"}
    if body.resolution not in allowed_resolutions:
        raise HTTPException(status_code=400, detail="Resolution must be UnderReview, Resolved, or Dismissed")

    try:
        oid = ObjectId(report_id)
    except (InvalidId, TypeError):
        raise HTTPException(status_code=400, detail="Invalid report ID")

    existing = await db.reports.find_one({"_id": oid})
    if not existing:
        raise HTTPException(status_code=404, detail="Report not found")

    prev_status = existing.get("status", "Open")
    if prev_status in {"Resolved", "Dismissed"}:
        raise HTTPException(status_code=400, detail="Report is already closed")

    now = datetime.now(timezone.utc)
    update_set: Dict[str, Any] = {
        "status": body.resolution,
        "updated_at": now,
    }
    if body.admin_notes is not None:
        update_set["admin_notes"] = body.admin_notes.strip()[:500] or None

    if body.resolution == "UnderReview":
        update_set["reviewed_by"] = auth.user_id
        update_set["reviewed_at"] = now
    else:
        update_set["resolved_by"] = auth.user_id
        update_set["resolved_at"] = now

    res = await db.reports.update_one(
        {"_id": oid, "status": {"$in": ["Open", "UnderReview"]}},
        {"$set": update_set},
    )
    if res.modified_count != 1:
        raise HTTPException(status_code=409, detail="Report status changed concurrently")

    await record_audit_event(
        db,
        event_type="admin_resolve_report",
        actor_id=auth.user_id,
        actor_role="admin",
        book_id=existing.get("book_id") if isinstance(existing.get("book_id"), ObjectId) else None,
        details={
            "report_id": report_id,
            "target_user_id": existing.get("target_user_id") or existing.get("seller_id"),
            "from_status": prev_status,
            "to_status": body.resolution,
            "resolution": body.resolution,
            "admin_notes": update_set.get("admin_notes"),
        },
    )

    return {"success": True, "message": f"Report ကို {body.resolution} အဖြစ် မှတ်သားပြီးပါပြီ။"}


# ---------------------------------------------------------------------------
# Audit Logs
# ---------------------------------------------------------------------------


@router.get("/audit-logs", response_model=AuditLogsPage)
async def list_audit_logs(
    event_type: Optional[str] = Query(None),
    actor_id: Optional[int] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=50),
    auth: AuthContext = Depends(require_admin),
    db: AsyncDatabase = Depends(get_db),
):
    """Retrieve append-only marketplace & moderation audit logs."""
    query: Dict[str, Any] = {}
    if event_type and event_type != "all":
        query["event_type"] = event_type
    if actor_id is not None:
        query["actor_id"] = actor_id

    skip = (page - 1) * page_size
    total = await db.audit_logs.count_documents(query)
    cursor = db.audit_logs.find(query).sort("created_at", -1).skip(skip).limit(page_size)

    items = []
    async for doc in cursor:
        items.append(
            AuditLogItem(
                id=str(doc["_id"]),
                event_type=doc.get("event_type", "unknown"),
                actor_id=doc.get("actor_id"),
                actor_role=doc.get("actor_role", "system"),
                book_id=str(doc["book_id"]) if doc.get("book_id") else None,
                purchase_request_id=str(doc["purchase_request_id"]) if doc.get("purchase_request_id") else None,
                details=doc.get("details") or {},
                created_at=doc.get("created_at", datetime.now(timezone.utc)),
            )
        )

    return AuditLogsPage(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        has_next=(skip + page_size) < total,
    )
