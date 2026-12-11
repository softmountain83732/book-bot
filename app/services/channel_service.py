"""Helpers for publishing and synchronizing marketplace listings in a channel."""
import logging
import re
from typing import Any, List, Optional, Tuple

from telegram import Bot, InputMediaPhoto
from telegram.error import TelegramError

from app.config import settings
from app.keyboards.book_actions import purchase_keyboard

logger = logging.getLogger(__name__)

TELEGRAM_CAPTION_LIMIT = 1024
TELEGRAM_TEXT_LIMIT = 4096

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def normalize_chat_id(value: str | int) -> str | int:
    """Convert numeric Telegram chat IDs to integers."""
    if isinstance(value, int):
        return value

    value = str(value).strip()
    if value.lstrip("-").isdigit():
        return int(value)
    return value


def sanitize_channel_text(value: Any) -> str:
    """Sanitize plain-text fields for safe Telegram channel messages without stripping natural punctuation."""
    if value is None:
        return ""
    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    text = _CONTROL_CHARS_RE.sub("", text)
    # Collapse excessive blank lines while preserving user line breaks
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def format_semester(year, semester) -> str:
    """Return the semester label for the current university year structure.

    Year 2 moved from the old 1/2 labels to 3/4. Older Year 2 records are
    still stored with 1, 2, or Both, so those legacy values are interpreted
    as 3, 4, and 3 & 4 respectively. Other years retain 1/2.
    """
    year_is_two = str(year).strip() == "2"
    raw = str(semester if semester is not None else "N/A").strip()
    if not raw:
        return "N/A"

    normalized = raw.lower().replace("(နှစ်ခုလုံး)", "").strip()
    compact = "".join(normalized.split())

    both_values = {"both", "1&2", "3&4"}
    if compact in both_values:
        label = "3 & 4" if year_is_two else "1 & 2"
        return f"{label} (နှစ်ခုလုံး)"

    if year_is_two:
        # Backward compatibility for existing Year 2 listings.
        if compact == "1":
            return "3"
        if compact == "2":
            return "4"
    else:
        if compact == "1":
            return "1"
        if compact == "2":
            return "2"

    return raw


def build_book_caption(book: dict) -> str:
    """Build the public text/caption for a book listing (including Mini App condition_details)."""
    price = book.get("price")
    if book.get("is_negotiable"):
        price_text = "ဈေးညှိနှိုင်း"
    elif isinstance(price, (int, float)):
        price_text = f"{price:,.0f} MMK"
    else:
        price_text = "ဈေးနှုန်း မသတ်မှတ်ထားပါ"

    semester = format_semester(book.get("year"), book.get("semester", "N/A"))
    title = sanitize_channel_text(book.get("title", "Untitled")) or "Untitled"
    major = sanitize_channel_text(book.get("major", "N/A")) or "N/A"
    condition = sanitize_channel_text(book.get("condition", "N/A")) or "N/A"
    details = sanitize_channel_text(book.get("condition_details") or book.get("description") or "")

    lines = [
        f"📚 {title}",
        "",
        f"🎓 Major: {major}",
        f'📖 Year: {book.get("year", "N/A")}',
        f"📑 Semester: {semester}",
        f"💰 ဈေးနှုန်း: {price_text}",
        f"📝 အခြေအနေ: {condition}",
    ]
    if details:
        lines.append(f"📄 အသေးစိတ်: {details}")

    lines.extend(["", f'🆔 Book ID: {book["_id"]}'])
    caption = "\n".join(lines)

    status = book.get("status", "Available")
    if status == "Pending":
        caption += "\n\n⏳ ဒီစာအုပ်ကို ဝယ်ယူရန် ညှိနှိုင်းနေဆဲ ဖြစ်ပါသည်။"
    elif status == "Sold":
        caption += "\n\n❌ ရောင်းထွက်သွားပါပြီ (Sold Out)"
    elif status == "Cancelled":
        if book.get("admin_hidden"):
            caption += "\n\n🚫 Admin မှ ဒီ Listing ကို ဖယ်ရှားထားပါသည်။"
        else:
            caption += "\n\n🗑️ ရောင်းသူမှ ရောင်းချမှုကို ပယ်ဖျက်လိုက်ပါသည်။"
    elif status == "Delisted":
        caption += "\n\n⏸️ ရောင်းသူမှ ယာယီ Delist လုပ်ထားသော Listing ဖြစ်ပါသည်။"
    elif status == "Deleted":
        caption += "\n\n🗑️ ဒီ Listing ကို ရောင်းသူမှ ဖယ်ရှားထားပါသည်။"

    return caption


def _split_at_boundary(text: str, limit: int) -> Tuple[str, str]:
    """Split text cleanly on newline or whitespace within limit."""
    if len(text) <= limit:
        return text, ""
    cut = text.rfind("\n", 0, limit)
    if cut < limit // 2:
        cut = text.rfind(" ", 0, limit)
    if cut <= 0:
        cut = limit
    return text[:cut].rstrip(), text[cut:].lstrip()


def split_channel_message(
    text: str,
    max_first: int = TELEGRAM_CAPTION_LIMIT,
    max_followup: int = TELEGRAM_TEXT_LIMIT,
    book_title: str = "",
    book_id: str = "",
) -> Tuple[str, List[str]]:
    """Split overly long Telegram channel text/captions into primary + formatted follow-up chunks."""
    if len(text) <= max_first:
        return text, []

    notice = "\n\n... (အသေးစိတ်အပြည့်အစုံကို အောက်တွင် ဆက်ဖတ်ပါ)"
    first_budget = max(100, max_first - len(notice))
    head, remainder = _split_at_boundary(text, first_budget)
    first_part = head + notice

    header_title = sanitize_channel_text(book_title) or "Listing Details"
    prefix = f"📄 {header_title} (အသေးစိတ်အဆက်)\n🆔 Book ID: {book_id}\n\n"
    followup_budget = max(200, max_followup - len(prefix))

    followups: List[str] = []
    remaining = remainder
    while remaining:
        chunk, remaining = _split_at_boundary(remaining, followup_budget)
        if chunk:
            followups.append(prefix + chunk)

    return first_part, followups


async def publish_book_to_channel(
    db,
    bot: Bot,
    book: dict,
) -> Tuple[bool, List[int]]:
    """Atomically guard and publish a listing to the Telegram Channel with follow-up support."""
    book_id = book["_id"]
    if not settings.channel_id:
        await db.books.update_one({"_id": book_id}, {"$set": {"channel_sync_error": True}})
        return False, []

    # Atomic duplicate-publish prevention
    claimed = await db.books.find_one_and_update(
        {
            "_id": book_id,
            "channel_message_id": None,
            "channel_publishing": {"$ne": True},
        },
        {"$set": {"channel_publishing": True}},
    )
    if claimed is None:
        # Also allow docs where channel_message_id field doesn't exist yet
        claimed = await db.books.find_one_and_update(
            {
                "_id": book_id,
                "channel_message_id": {"$exists": False},
                "channel_publishing": {"$ne": True},
            },
            {"$set": {"channel_publishing": True}},
        )
    if claimed is None:
        logger.info("Skipping duplicate channel publish for book %s", book_id)
        return False, []

    channel_id = normalize_chat_id(settings.channel_id)
    photo_file_ids = book.get("photo_file_ids") or (
        [book["photo_file_id"]] if book.get("photo_file_id") else []
    )
    full_caption = build_book_caption(book)
    published_message_ids: List[int] = []
    followup_ids: List[int] = []

    try:
        if len(photo_file_ids) == 1:
            first_caption, followups = split_channel_message(
                full_caption,
                max_first=TELEGRAM_CAPTION_LIMIT,
                book_title=book.get("title", ""),
                book_id=str(book_id),
            )
            posted = await bot.send_photo(
                chat_id=channel_id,
                photo=photo_file_ids[0],
                caption=first_caption,
                reply_markup=purchase_keyboard(str(book_id), book.get("status", "Available")),
            )
            channel_message_id = posted.message_id
            published_message_ids.append(posted.message_id)
            channel_post_type = "photo"
            channel_photo_message_ids = [posted.message_id]

            for chunk in followups:
                f_msg = await bot.send_message(
                    chat_id=channel_id,
                    text=chunk,
                    reply_to_message_id=posted.message_id,
                )
                followup_ids.append(f_msg.message_id)
                published_message_ids.append(f_msg.message_id)
        else:
            media = [InputMediaPhoto(media=fid) for fid in photo_file_ids]
            media_messages = await bot.send_media_group(chat_id=channel_id, media=media)
            published_message_ids.extend(item.message_id for item in media_messages)

            first_text, followups = split_channel_message(
                full_caption,
                max_first=TELEGRAM_TEXT_LIMIT,
                book_title=book.get("title", ""),
                book_id=str(book_id),
            )
            info_post = await bot.send_message(
                chat_id=channel_id,
                text=first_text,
                reply_markup=purchase_keyboard(str(book_id), book.get("status", "Available")),
            )
            channel_message_id = info_post.message_id
            published_message_ids.append(info_post.message_id)
            channel_post_type = "text"
            channel_photo_message_ids = [m.message_id for m in media_messages]

            for chunk in followups:
                f_msg = await bot.send_message(
                    chat_id=channel_id,
                    text=chunk,
                    reply_to_message_id=info_post.message_id,
                )
                followup_ids.append(f_msg.message_id)
                published_message_ids.append(f_msg.message_id)

        await db.books.update_one(
            {"_id": book_id},
            {
                "$set": {
                    "channel_id": channel_id,
                    "channel_message_id": channel_message_id,
                    "channel_post_type": channel_post_type,
                    "channel_photo_message_ids": channel_photo_message_ids,
                    "channel_followup_message_ids": followup_ids,
                    "channel_sync_error": False,
                },
                "$unset": {"channel_publishing": ""},
            },
        )
        return True, published_message_ids
    except Exception:
        logger.exception("Could not publish new book %s to channel %s", book_id, channel_id)
        for mid in published_message_ids:
            try:
                await bot.delete_message(chat_id=channel_id, message_id=mid)
            except TelegramError:
                pass
        await db.books.update_one(
            {"_id": book_id},
            {
                "$set": {"channel_sync_error": True},
                "$unset": {"channel_publishing": ""},
            },
        )
        return False, []


async def update_book_channel(
    bot: Bot,
    book: dict,
    status: str | None = None,
    update_photo: bool = False,
) -> None:
    """Update a listing's channel text/caption and inline buttons.

    Older listings and single-photo listings use a photo message with a
    caption. Multi-photo listings use an album followed by a separate text
    message carrying the listing details and inline buttons.
    """
    message_id = book.get("channel_message_id")
    channel_id = book.get("channel_id")
    if not message_id or not channel_id:
        raise ValueError(f"Book {book.get('_id')} has no channel post reference.")

    updated_book = dict(book)
    if status is not None:
        updated_book["status"] = status

    keyboard = purchase_keyboard(
        book_id=str(updated_book["_id"]),
        status=updated_book.get("status", "Available"),
    )
    normalized_channel_id = normalize_chat_id(channel_id)
    caption = build_book_caption(updated_book)
    post_type = updated_book.get("channel_post_type", "photo")

    if post_type == "text":
        caption, _ = split_channel_message(
            caption,
            max_first=TELEGRAM_TEXT_LIMIT,
            book_title=updated_book.get("title", ""),
            book_id=str(updated_book["_id"]),
        )
        if update_photo:
            photo_message_ids = updated_book.get("channel_photo_message_ids") or []
            photo_file_ids = updated_book.get("photo_file_ids") or []
            if not photo_message_ids or not photo_file_ids:
                raise ValueError(f"Book {updated_book.get('_id')} has no editable channel photo.")
            await bot.edit_message_media(
                chat_id=normalized_channel_id,
                message_id=int(photo_message_ids[0]),
                media=InputMediaPhoto(media=photo_file_ids[0]),
            )
        await bot.edit_message_text(
            chat_id=normalized_channel_id,
            message_id=int(message_id),
            text=caption,
            reply_markup=keyboard,
        )
        return

    caption, _ = split_channel_message(
        caption,
        max_first=TELEGRAM_CAPTION_LIMIT,
        book_title=updated_book.get("title", ""),
        book_id=str(updated_book["_id"]),
    )
    if update_photo:
        photo_file_id = updated_book.get("photo_file_id")
        if not photo_file_id:
            raise ValueError(f"Book {updated_book.get('_id')} has no photo_file_id.")
        await bot.edit_message_media(
            chat_id=normalized_channel_id,
            message_id=int(message_id),
            media=InputMediaPhoto(media=photo_file_id, caption=caption),
            reply_markup=keyboard,
        )
    else:
        await bot.edit_message_caption(
            chat_id=normalized_channel_id,
            message_id=int(message_id),
            caption=caption,
            reply_markup=keyboard,
        )
