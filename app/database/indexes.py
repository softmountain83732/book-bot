"""MongoDB indexes used by the existing marketplace collections."""
from pymongo import ASCENDING, DESCENDING


async def create_indexes(db) -> None:
    """Create indexes aligned with the Bookbot collection/query patterns."""
    # Books
    await db.books.create_index([("status", ASCENDING), ("created_at", DESCENDING)])
    await db.books.create_index([("seller_id", ASCENDING)])
    await db.books.create_index([("current_buyer_id", ASCENDING)])
    await db.books.create_index([("year", ASCENDING), ("major_slug", ASCENDING), ("status", ASCENDING)])

    # Purchase request history and lifecycle worker scans
    await db.purchase_requests.create_index([("book_id", ASCENDING), ("created_at", DESCENDING)])
    await db.purchase_requests.create_index([("buyer_id", ASCENDING)])
    await db.purchase_requests.create_index([("status", ASCENDING), ("created_at", ASCENDING)])
    await db.purchase_requests.create_index(
        [("book_id", ASCENDING), ("buyer_id", ASCENDING), ("status", ASCENDING)],
        name="book_buyer_request_state",
    )

    # Recovery copy for incomplete /sell conversations across process restarts.
    await db.sell_drafts.create_index([("updated_at", DESCENDING)], name="sell_draft_updated_at")

    # User reports
    await db.reports.create_index([("status", ASCENDING), ("created_at", DESCENDING)])
    await db.reports.create_index([("book_id", ASCENDING), ("status", ASCENDING)])
    await db.reports.create_index([("reporter_id", ASCENDING), ("created_at", DESCENDING)], name="report_rate_limit")
    await db.reports.create_index([("target_user_id", ASCENDING), ("status", ASCENDING)], sparse=True, name="report_target_user")

    # Safely upgrade one_open_report_per_user_book so user-only reports (book_id=None) don't collide
    try:
        existing_indexes = await db.reports.index_information()
        book_idx = existing_indexes.get("one_open_report_per_user_book")
        if book_idx:
            pfe = book_idx.get("partialFilterExpression", {})
            if "book_id" not in pfe:
                await db.reports.drop_index("one_open_report_per_user_book")
    except Exception:
        pass

    await db.reports.create_index(
        [("reporter_id", ASCENDING), ("book_id", ASCENDING)],
        unique=True,
        partialFilterExpression={"status": "Open", "book_id": {"$type": "objectId"}},
        name="one_open_report_per_user_book",
    )
    await db.reports.create_index(
        [("reporter_id", ASCENDING), ("target_user_id", ASCENDING)],
        unique=True,
        partialFilterExpression={
            "status": "Open",
            "target_user_id": {"$type": "number"},
            "target_type": {"$in": ["buyer", "seller", "user"]},
        },
        name="one_open_report_per_user_target",
    )

    # The key order and default index name preserve the original unique index.
    await db.favorites.create_index(
        [("user_id", ASCENDING), ("book_id", ASCENDING)],
        unique=True,
    )
    await db.favorites.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])

    # Helpful lookup indexes; safe to add to existing deployments.
    await db.users.create_index([("username", ASCENDING)], sparse=True)
    await db.users.create_index([("is_banned", ASCENDING)], sparse=True)
    await db.audit_logs.create_index([("created_at", DESCENDING)], name="audit_created_at_desc")
    await db.audit_logs.create_index([("event_type", ASCENDING), ("created_at", DESCENDING)], name="audit_event_created")
