"""Regression tests for Admin Dashboard stats, auth/error states, and Favorites."""
from datetime import datetime, timezone
from bson import ObjectId
from fastapi.testclient import TestClient

from app.api.auth import create_access_token
from app.api.deps import get_db
from app.api.main import app
from app.config import settings
from tests.fake_mongo import FakeAsyncDatabase


def _make_auth_headers(user_id: int, is_admin: bool = False) -> dict:
    token = create_access_token(user_id=user_id, is_admin=is_admin)
    return {"Authorization": f"Bearer {token}"}


def test_admin_stats_returns_real_aggregated_counts(monkeypatch):
    fake_db = FakeAsyncDatabase()
    admin_id = 1001
    monkeypatch.setattr(settings, "admin_ids_raw", str(admin_id))

    now = datetime.now(timezone.utc)
    fake_db.users.docs = [
        {"_id": admin_id, "username": "admin", "first_name": "Admin", "created_at": now},
        {"_id": 2001, "username": "alice", "first_name": "Alice", "created_at": now},
        {"_id": 2002, "username": "bob", "first_name": "Bob", "is_banned": True, "ban_reason": "Spam", "created_at": now},
    ]
    fake_db.books.docs = [
        {"_id": ObjectId(), "title": "Book A", "status": "Available", "seller_id": 2001, "created_at": now},
        {"_id": ObjectId(), "title": "Book B", "status": "Pending", "seller_id": 2001, "created_at": now},
        {"_id": ObjectId(), "title": "Book C", "status": "Sold", "seller_id": 2001, "created_at": now},
        {"_id": ObjectId(), "title": "Book D", "status": "Delisted", "seller_id": 2001, "created_at": now},
        {"_id": ObjectId(), "title": "Book E", "status": "PendingApproval", "seller_id": 2001, "created_at": now},
    ]
    fake_db.purchase_requests.docs = [
        {"_id": ObjectId(), "book_id": ObjectId(), "buyer_id": 2002, "seller_id": 2001, "status": "Pending", "created_at": now},
    ]
    fake_db.favorites.docs = [
        {"_id": ObjectId(), "user_id": 2001, "book_id": ObjectId(), "created_at": now},
    ]
    fake_db.reports.docs = [
        {"_id": ObjectId(), "status": "Open", "reporter_id": 2001, "created_at": now},
    ]
    fake_db.audit_logs.docs = [
        {"_id": ObjectId(), "event_type": "book_created", "actor_id": 2001, "actor_role": "seller", "details": {"title": "Book A"}, "created_at": now},
    ]

    app.dependency_overrides[get_db] = lambda: fake_db
    try:
        client = TestClient(app)
        res = client.get("/api/v1/admin/stats", headers=_make_auth_headers(admin_id, is_admin=True))
        assert res.status_code == 200
        body = res.json()
        assert body["total_users"] == 3
        assert body["banned_users"] == 1
        assert body["active_users"] == 2
        assert body["total_books"] == 5
        assert body["available_books"] == 1
        assert body["pending_books"] == 1
        assert body["pending_approval_books"] == 1
        assert body["sold_books"] == 1
        assert body["delisted_books"] == 1
        assert body["pending_requests"] == 1
        assert body["total_favorites"] == 1
        assert body["open_reports"] == 1
        assert len(body["recent_activity"]) == 1
    finally:
        app.dependency_overrides.clear()


def test_admin_stats_empty_db_returns_zeros(monkeypatch):
    fake_db = FakeAsyncDatabase()
    admin_id = 1001
    monkeypatch.setattr(settings, "admin_ids_raw", str(admin_id))

    app.dependency_overrides[get_db] = lambda: fake_db
    try:
        client = TestClient(app)
        res = client.get("/api/v1/admin/stats", headers=_make_auth_headers(admin_id, is_admin=True))
        assert res.status_code == 200
        body = res.json()
        assert body["total_users"] == 0
        assert body["total_books"] == 0
        assert body["open_reports"] == 0
        assert body["recent_activity"] == []
    finally:
        app.dependency_overrides.clear()


def test_non_admin_denied_on_all_admin_endpoints(monkeypatch):
    fake_db = FakeAsyncDatabase()
    monkeypatch.setattr(settings, "admin_ids_raw", "1001")
    normal_user = 2001
    fake_db.users.docs = [{"_id": normal_user, "username": "normal"}]

    app.dependency_overrides[get_db] = lambda: fake_db
    try:
        client = TestClient(app)
        headers = _make_auth_headers(normal_user, is_admin=False)
        for path in [
            "/api/v1/admin/stats",
            "/api/v1/admin/users",
            "/api/v1/admin/books",
            "/api/v1/admin/pending-listings",
            "/api/v1/admin/purchase-requests",
            "/api/v1/admin/reports",
            "/api/v1/admin/audit-logs",
        ]:
            res = client.get(path, headers=headers)
            assert res.status_code == 403, f"Expected 403 on {path}, got {res.status_code}"
    finally:
        app.dependency_overrides.clear()


def test_favorites_list_remove_isolation_and_unavailable():
    fake_db = FakeAsyncDatabase()
    now = datetime.now(timezone.utc)
    user_a = 3001
    user_b = 3002
    book_ok = ObjectId()
    book_deleted = ObjectId()
    book_other = ObjectId()

    fake_db.users.docs = [
        {"_id": user_a, "username": "user_a"},
        {"_id": user_b, "username": "user_b"},
    ]
    fake_db.books.docs = [
        {
            "_id": book_ok,
            "title": "Clean Code",
            "major": "CEIT",
            "major_slug": "ceit",
            "year": 3,
            "semester": 1,
            "price": 10000,
            "is_negotiable": False,
            "condition": "Used",
            "seller_id": 9999,
            "status": "Available",
            "photo_file_ids": ["f1"],
            "created_at": now,
        },
        {
            "_id": book_deleted,
            "title": "Deleted Book",
            "major": "CEIT",
            "major_slug": "ceit",
            "year": 1,
            "semester": 1,
            "seller_id": 9999,
            "status": "Deleted",
            "created_at": now,
        },
        {
            "_id": book_other,
            "title": "User B Book",
            "major": "EP",
            "major_slug": "ep",
            "year": 2,
            "semester": 3,
            "seller_id": 9999,
            "status": "Available",
            "created_at": now,
        },
    ]
    fake_db.favorites.docs = [
        {"_id": ObjectId(), "user_id": user_a, "book_id": book_ok, "created_at": now},
        {"_id": ObjectId(), "user_id": user_a, "book_id": book_deleted, "created_at": now},
        {"_id": ObjectId(), "user_id": user_b, "book_id": book_other, "created_at": now},
    ]

    app.dependency_overrides[get_db] = lambda: fake_db
    try:
        client = TestClient(app)
        headers_a = _make_auth_headers(user_a)

        # User A sees only their own 2 favorites (including graceful Deleted listing)
        r = client.get("/api/v1/favorites", headers=headers_a)
        assert r.status_code == 200
        data = r.json()
        assert data["total"] == 2
        ids = {item["_id"] for item in data["items"]}
        assert str(book_ok) in ids
        assert str(book_deleted) in ids
        assert str(book_other) not in ids

        deleted_item = next(item for item in data["items"] if item["_id"] == str(book_deleted))
        assert deleted_item["is_unavailable"] is True

        # Remove favorite persists
        del_res = client.delete(f"/api/v1/favorites/{book_deleted}", headers=headers_a)
        assert del_res.status_code == 200
        assert del_res.json()["is_favorite"] is False

        r2 = client.get("/api/v1/favorites", headers=headers_a)
        assert r2.json()["total"] == 1
        assert r2.json()["items"][0]["_id"] == str(book_ok)
    finally:
        app.dependency_overrides.clear()
