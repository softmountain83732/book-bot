"""Tests for Telegram Channel publishing with Mini App descriptions, splitting, and duplicate guard."""
from unittest.mock import AsyncMock, MagicMock
import asyncio
from bson import ObjectId

from app.config import settings
from app.services.channel_service import (
    TELEGRAM_CAPTION_LIMIT,
    build_book_caption,
    publish_book_to_channel,
    sanitize_channel_text,
    split_channel_message,
)


def test_build_book_caption_includes_mini_app_condition_details():
    oid = ObjectId()
    book = {
        "_id": oid,
        "title": "Engineering Mechanics",
        "major": "Civil",
        "year": 2,
        "semester": 3,
        "price": 12000,
        "is_negotiable": False,
        "condition": "Used",
        "condition_details": "Minor highlights on chapters 1-3, clean cover.",
        "status": "Available",
    }
    caption = build_book_caption(book)
    assert "Engineering Mechanics" in caption
    assert "📝 အခြေအနေ: Used" in caption
    assert "📄 အသေးစိတ်: Minor highlights on chapters 1-3, clean cover." in caption
    assert f"🆔 Book ID: {oid}" in caption


def test_build_book_caption_bot_listing_without_details_unchanged():
    oid = ObjectId()
    book = {
        "_id": oid,
        "title": "Signals & Systems",
        "major": "EC",
        "year": 3,
        "semester": 1,
        "price": None,
        "is_negotiable": True,
        "condition": "Good",
        "status": "Available",
    }
    caption = build_book_caption(book)
    assert "Signals & Systems" in caption
    assert "📝 အခြေအနေ: Good" in caption
    assert "📄 အသေးစိတ်:" not in caption


def test_sanitize_and_special_characters_handled_safely():
    raw = "Line 1 <script>alert(1)</script> & *bold* _italic_\x00\n\n\n\nLine 2"
    cleaned = sanitize_channel_text(raw)
    assert "\x00" not in cleaned
    assert "\n\n\n" not in cleaned
    assert "Line 1" in cleaned and "Line 2" in cleaned


def test_split_channel_message_long_caption_creates_followups():
    oid = str(ObjectId())
    long_details = ("Condition note sentence with lots of details. " * 40).strip()
    book = {
        "_id": oid,
        "title": "Thermodynamics",
        "major": "Mechanical",
        "year": 3,
        "semester": 1,
        "price": 15000,
        "is_negotiable": False,
        "condition": "Used",
        "condition_details": long_details,
        "status": "Available",
    }
    full = build_book_caption(book)
    assert len(full) > TELEGRAM_CAPTION_LIMIT

    head, followups = split_channel_message(
        full,
        max_first=TELEGRAM_CAPTION_LIMIT,
        book_title="Thermodynamics",
        book_id=oid,
    )
    assert len(head) <= TELEGRAM_CAPTION_LIMIT
    assert len(followups) >= 1
    assert "Thermodynamics" in followups[0]
    assert oid in followups[0]
    # All details content preserved in followups
    combined = head + "\n" + "\n".join(followups)
    assert "Condition note sentence with lots of details." in combined


def test_publish_book_to_channel_splits_and_prevents_duplicates(monkeypatch):
    async def _run():
        monkeypatch.setattr(settings, "channel_id", "-1001234567890")
        oid = ObjectId()
        book = {
            "_id": oid,
            "title": "Digital Design",
            "major": "CEIT",
            "year": 2,
            "semester": 3,
            "price": 8000,
            "is_negotiable": False,
            "condition": "Used",
            "condition_details": "Very detailed condition description " * 45,
            "photo_file_ids": ["file_1"],
            "photo_file_id": "file_1",
            "status": "Available",
        }

        state = {"book": dict(book)}

        async def fake_find_one_and_update(filt, update):
            b = state["book"]
            if filt.get("channel_publishing") == {"$ne": True} and b.get("channel_publishing"):
                return None
            if "channel_message_id" in filt:
                cond = filt["channel_message_id"]
                if cond is None and b.get("channel_message_id") is not None:
                    return None
                if cond == {"$exists": False} and "channel_message_id" in b:
                    return None
            b.update(update.get("$set", {}))
            return dict(b)

        async def fake_update_one(filt, update):
            b = state["book"]
            b.update(update.get("$set", {}))
            for k in update.get("$unset", {}):
                b.pop(k, None)
            return MagicMock(modified_count=1)

        fake_db = MagicMock()
        fake_db.books.find_one_and_update = AsyncMock(side_effect=fake_find_one_and_update)
        fake_db.books.update_one = AsyncMock(side_effect=fake_update_one)

        msg_counter = {"n": 100}

        async def fake_send_photo(**kwargs):
            msg_counter["n"] += 1
            assert len(kwargs["caption"]) <= TELEGRAM_CAPTION_LIMIT
            return MagicMock(message_id=msg_counter["n"])

        async def fake_send_message(**kwargs):
            msg_counter["n"] += 1
            return MagicMock(message_id=msg_counter["n"])

        fake_bot = MagicMock()
        fake_bot.send_photo = AsyncMock(side_effect=fake_send_photo)
        fake_bot.send_message = AsyncMock(side_effect=fake_send_message)

        ok, msg_ids = await publish_book_to_channel(fake_db, fake_bot, state["book"])
        assert ok is True
        assert len(msg_ids) >= 2  # Photo + at least 1 follow-up message
        assert state["book"]["channel_message_id"] == 101
        assert len(state["book"]["channel_followup_message_ids"]) >= 1

        # Second publish attempt must be skipped to prevent duplicate channel messages
        ok_dup, msg_ids_dup = await publish_book_to_channel(fake_db, fake_bot, state["book"])
        assert ok_dup is False
        assert msg_ids_dup == []
        assert fake_bot.send_photo.await_count == 1

    asyncio.run(_run())
