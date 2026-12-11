"""Tests for Phase 1 (Reporting & Buyer Spam Protection) and Phase 5 & 7 (Moderation & Audit)."""
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch
from bson import ObjectId
from fastapi.testclient import TestClient

from app.api.auth import create_access_token
from app.api.deps import get_db
from app.api.main import app
from app.config import settings
from tests.fake_mongo import FakeAsyncDatabase


def _hdr(user_id: int, is_admin: bool = False) -> dict:
    return {"Authorization": f"Bearer {create_access_token(user_id=user_id, is_admin=is_admin)}"}


def test_first_time_buyer_and_spam_buyer_reporting(monkeypatch):
    fake_db = FakeAsyncDatabase()
    monkeypatch.setattr(settings, "admin_ids_raw", "1001")
    now = datetime.now(timezone.utc)
    buyer_new = 4001
    seller = 4002
    spam_buyer = 4003
    book_id = ObjectId()

    fake_db.users.docs = [
        {"_id": 1001, "username": "admin", "first_name": "Admin"},
        {"_id": buyer_new, "username": "newbie", "first_name": "Newbie"},
        {"_id": seller, "username": "seller1", "first_name": "Seller"},
        {"_id": spam_buyer, "username": "spammer", "first_name": "Spam"},
    ]
    fake_db.books.docs = [
        {"_id": book_id, "title": "Calculus", "seller_id": seller, "status": "Available", "created_at": now}
    ]
    # Zero completed purchases for buyer_new!

    app.dependency_overrides[get_db] = lambda: fake_db
    try:
        client = TestClient(app)

        # 1. First-time buyer with no completed purchases can report a listing
        r1 = client.post(
            "/api/v1/reports",
            json={"target_type": "listing", "book_id": str(book_id), "category": "fake", "description": "Wrong edition"},
            headers=_hdr(buyer_new),
        )
        assert r1.status_code == 200
        assert r1.json()["success"] is True

        # 2. Duplicate open report for same book is rejected (409)
        r_dup = client.post(
            "/api/v1/reports",
            json={"target_type": "listing", "book_id": str(book_id), "category": "fake", "description": "Again"},
            headers=_hdr(buyer_new),
        )
        assert r_dup.status_code == 409

        # 3. Seller can report spam buyer
        r2 = client.post(
            "/api/v1/reports",
            json={"target_type": "buyer", "target_user_id": spam_buyer, "category": "spam_buyer", "description": "Cancels repeatedly"},
            headers=_hdr(seller),
        )
        assert r2.status_code == 200

        # 4. Self-reporting blocked (400)
        r_self = client.post(
            "/api/v1/reports",
            json={"target_type": "listing", "book_id": str(book_id), "category": "fake"},
            headers=_hdr(seller),
        )
        assert r_self.status_code == 400

        # 5. Unauthorized user cannot read private reports
        r_unauth = client.get("/api/v1/admin/reports", headers=_hdr(buyer_new))
        assert r_unauth.status_code == 403

        # 6. Admin can filter and transition report Open -> UnderReview -> Resolved
        admin_list = client.get("/api/v1/admin/reports?status=Open&category=spam_buyer", headers=_hdr(1001, True))
        assert admin_list.status_code == 200
        items = admin_list.json()["items"]
        assert len(items) == 1
        rep_id = items[0]["id"]

        res_review = client.post(
            f"/api/v1/admin/reports/{rep_id}/resolve",
            json={"resolution": "UnderReview", "admin_notes": "Checking buyer history"},
            headers=_hdr(1001, True),
        )
        assert res_review.status_code == 200

        res_done = client.post(
            f"/api/v1/admin/reports/{rep_id}/resolve",
            json={"resolution": "Resolved", "admin_notes": "Confirmed spam"},
            headers=_hdr(1001, True),
        )
        assert res_done.status_code == 200
        assert any(a["event_type"] == "admin_resolve_report" for a in fake_db.audit_logs.docs)
    finally:
        app.dependency_overrides.clear()


def test_report_rate_limiting(monkeypatch):
    fake_db = FakeAsyncDatabase()
    now = datetime.now(timezone.utc)
    reporter = 5001
    fake_db.users.docs = [{"_id": reporter, "username": "rep"}]
    # Seed 5 recent reports in the last 10 minutes
    for i in range(5):
        fake_db.users.docs.append({"_id": 6000 + i, "username": f"target{i}"})
        fake_db.reports.docs.append({
            "_id": ObjectId(),
            "reporter_id": reporter,
            "target_user_id": 6000 + i,
            "target_type": "user",
            "status": "Open",
            "created_at": now - timedelta(minutes=2),
        })
    fake_db.users.docs.append({"_id": 6099, "username": "target99"})

    app.dependency_overrides[get_db] = lambda: fake_db
    try:
        client = TestClient(app)
        res = client.post(
            "/api/v1/reports",
            json={"target_type": "user", "target_user_id": 6099, "category": "harassment", "description": "6th report"},
            headers=_hdr(reporter),
        )
        assert res.status_code == 429
    finally:
        app.dependency_overrides.clear()


def test_ban_unban_enforcement_and_admin_protection(monkeypatch):
    fake_db = FakeAsyncDatabase()
    admin_id = 1001
    target_id = 7001
    monkeypatch.setattr(settings, "admin_ids_raw", str(admin_id))
    now = datetime.now(timezone.utc)
    book_id = ObjectId()

    fake_db.users.docs = [
        {"_id": admin_id, "username": "admin"},
        {"_id": target_id, "username": "baduser"},
    ]
    fake_db.books.docs = [
        {"_id": book_id, "title": "Linear Algebra", "seller_id": admin_id, "status": "Available", "created_at": now}
    ]

    app.dependency_overrides[get_db] = lambda: fake_db
    try:
        client = TestClient(app)
        admin_headers = _hdr(admin_id, True)

        # Admin cannot ban themselves or another admin
        self_ban = client.post(f"/api/v1/admin/users/{admin_id}/ban", json={"reason": "Test ban"}, headers=admin_headers)
        assert self_ban.status_code == 400

        # Temporary ban
        temp_ban = client.post(
            f"/api/v1/admin/users/{target_id}/ban",
            json={"reason": "Repeated spam requests", "duration_hours": 24},
            headers=admin_headers,
        )
        assert temp_ban.status_code == 200

        # Banned user blocked from direct API write calls
        target_headers = _hdr(target_id)
        for method, path, payload in [
            ("post", "/api/v1/purchases/buy", {"book_id": str(book_id)}),
            ("post", f"/api/v1/favorites/{book_id}", None),
            ("post", "/api/v1/reports", {"target_type": "listing", "book_id": str(book_id), "category": "fake"}),
            ("post", "/api/v1/sell/publish", {
                "title": "X", "major_slug": "ceit", "year": 1, "semester": 1,
                "price": 1000, "is_negotiable": False, "condition": "Used", "photo_file_ids": ["p1"]
            }),
        ]:
            r = getattr(client, method)(path, json=payload, headers=target_headers)
            assert r.status_code == 403, f"Banned user was not blocked on {path}: {r.status_code}"

        # Simulate expired temporary ban -> automatically allowed
        fake_db.users.docs[1]["ban_expires_at"] = now - timedelta(minutes=5)
        r_fav_after_expiry = client.post(f"/api/v1/favorites/{book_id}", headers=target_headers)
        assert r_fav_after_expiry.status_code == 200

        # Permanent ban + explicit unban
        perm_ban = client.post(
            f"/api/v1/admin/users/{target_id}/ban",
            json={"reason": "Severe fraud"},
            headers=admin_headers,
        )
        assert perm_ban.status_code == 200
        assert client.post("/api/v1/purchases/buy", json={"book_id": str(book_id)}, headers=target_headers).status_code == 403

        unban = client.post(
            f"/api/v1/admin/users/{target_id}/unban",
            json={"reason": "Appealed successfully"},
            headers=admin_headers,
        )
        assert unban.status_code == 200
        assert fake_db.users.docs[1]["is_banned"] is False

        audit_types = [a["event_type"] for a in fake_db.audit_logs.docs]
        assert "admin_ban_user" in audit_types
        assert "admin_unban_user" in audit_types
    finally:
        app.dependency_overrides.clear()


def test_force_reopen_and_pending_listing_approval(monkeypatch):
    fake_db = FakeAsyncDatabase()
    admin_id = 1001
    seller_id = 8001
    buyer_id = 8002
    monkeypatch.setattr(settings, "admin_ids_raw", str(admin_id))
    now = datetime.now(timezone.utc)

    book_pending = ObjectId()
    book_sold = ObjectId()
    book_deleted = ObjectId()
    book_approval = ObjectId()
    book_reject = ObjectId()
    pr_id = ObjectId()

    fake_db.users.docs = [
        {"_id": admin_id, "username": "admin"},
        {"_id": seller_id, "username": "seller"},
        {"_id": buyer_id, "username": "buyer"},
    ]
    fake_db.books.docs = [
        {
            "_id": book_pending, "title": "Stuck Pending", "major": "CEIT", "major_slug": "ceit",
            "year": 1, "semester": 1, "price": 5000, "condition": "Used", "seller_id": seller_id,
            "current_buyer_id": buyer_id, "status": "Pending", "photo_file_ids": ["p1"], "created_at": now,
        },
        {
            "_id": book_sold, "title": "Already Sold", "major": "CEIT", "major_slug": "ceit",
            "year": 1, "semester": 1, "seller_id": seller_id, "status": "Sold", "created_at": now,
        },
        {
            "_id": book_deleted, "title": "Deleted Forever", "major": "CEIT", "major_slug": "ceit",
            "year": 1, "semester": 1, "seller_id": seller_id, "status": "Deleted", "created_at": now,
        },
        {
            "_id": book_approval, "title": "Pending Approval Book", "major": "Architecture", "major_slug": "arch",
            "year": 1, "semester": 1, "price": 7000, "condition": "Used", "condition_details": "Clean pages",
            "seller_id": seller_id, "status": "PendingApproval", "photo_file_ids": ["p2"], "created_at": now,
        },
        {
            "_id": book_reject, "title": "Bad Approval Book", "major": "EC", "major_slug": "ec",
            "year": 2, "semester": 3, "price": 9000, "condition": "Used",
            "seller_id": seller_id, "status": "PendingApproval", "photo_file_ids": ["p3"], "created_at": now,
        },
    ]
    fake_db.purchase_requests.docs = [
        {"_id": pr_id, "book_id": book_pending, "buyer_id": buyer_id, "seller_id": seller_id, "status": "Pending", "created_at": now},
    ]

    app.dependency_overrides[get_db] = lambda: fake_db
    try:
        client = TestClient(app)
        admin_headers = _hdr(admin_id, True)

        # Sold and Deleted cannot be force reopened
        assert client.post(f"/api/v1/admin/books/{book_sold}/reopen", json={"reason": "Try sold"}, headers=admin_headers).status_code == 400
        assert client.post(f"/api/v1/admin/books/{book_deleted}/reopen", json={"reason": "Try del"}, headers=admin_headers).status_code == 400

        # Pending with active request requires explicit confirmation (409 then 200)
        assert client.post(
            f"/api/v1/admin/books/{book_pending}/reopen",
            json={"reason": "Buyer ghosted", "release_active_request": False},
            headers=admin_headers,
        ).status_code == 409

        r_reopen = client.post(
            f"/api/v1/admin/books/{book_pending}/reopen",
            json={"reason": "Buyer ghosted 72h", "release_active_request": True},
            headers=admin_headers,
        )
        assert r_reopen.status_code == 200
        assert r_reopen.json()["released_requests"] == 1
        reopened_doc = next(b for b in fake_db.books.docs if b["_id"] == book_pending)
        assert reopened_doc["status"] == "Available"
        assert reopened_doc["current_buyer_id"] is None
        assert fake_db.purchase_requests.docs[0]["status"] == "ReleasedByAdmin"

        # Pending Approval queue
        q_res = client.get("/api/v1/admin/pending-listings?kind=approval", headers=admin_headers)
        assert q_res.status_code == 200
        assert q_res.json()["total"] == 2

        with patch("app.api.routes.admin_routes.publish_book_to_channel", new=AsyncMock(return_value=(True, [999]))), \
             patch("app.api.routes.admin_routes.Bot.send_message", new=AsyncMock()):
            app_res = client.post(f"/api/v1/admin/pending-listings/{book_approval}/approve", headers=admin_headers)
            assert app_res.status_code == 200
            approved_doc = next(b for b in fake_db.books.docs if b["_id"] == book_approval)
            assert approved_doc["status"] == "Available"

            rej_res = client.post(
                f"/api/v1/admin/pending-listings/{book_reject}/reject",
                json={"reason": "Blurry photo"},
                headers=admin_headers,
            )
            assert rej_res.status_code == 200
            rejected_doc = next(b for b in fake_db.books.docs if b["_id"] == book_reject)
            assert rejected_doc["status"] == "Rejected"
            assert rejected_doc["rejection_reason"] == "Blurry photo"

        audit_types = [a["event_type"] for a in fake_db.audit_logs.docs]
        assert "admin_force_reopen_book" in audit_types
        assert "admin_approve_listing" in audit_types
        assert "admin_reject_listing" in audit_types
    finally:
        app.dependency_overrides.clear()
