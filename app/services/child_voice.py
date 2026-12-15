"""Words the child chooses to send: notes on a request and free opinions.

Nothing here is collected automatically. Texts are encrypted at rest, removed after
90 days with the rest of the history, and never change a rule by themselves.
"""

from __future__ import annotations

import unicodedata
from datetime import UTC, datetime, time, timedelta
from typing import Annotated, Iterable

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import ChildOpinion, Device, RequestNote
from app.security.data_cipher import DataCipher, EncryptedValue
from app.services.usage_reports import REPORT_TZ

NOTE_MAX_LENGTH = 200
OPINION_MAX_LENGTH = 300
OPINIONS_PER_DAY = 3
OPINIONS_SHOWN = 20
_NOTE_PURPOSE = "request_notes.text"
_OPINION_PURPOSE = "child_opinions.text"
_REPLY_PURPOSE = "child_opinions.reply"

# Ready sentences for the parent; they only fill the box and can still be edited.
PARENT_NOTE_CHOICES = {
    "extra_time": ("Đến giờ ngủ rồi con", "Làm bài xong rồi chơi tiếp nhé", "Hôm nay con đã dùng đủ rồi",
                   "Con ngoan, bố mẹ đồng ý"),
    "false_block": ("Bố mẹ đã xem, trang này ổn", "Trang này chưa hợp tuổi con", "Để tối bố mẹ xem cùng con"),
    "reward": ("Con làm tốt lắm", "Con làm lại phần còn thiếu nhé", "Bố mẹ chưa thấy kết quả"),
}
OPINION_TOPICS = {
    "time": {"label": "Giờ chơi", "path": "schedule", "action": "Chỉnh lịch tuần",
             "choices": ("Bố mẹ sẽ nghĩ thêm và nói với con tối nay", "Được, cuối tuần này mình thử nhé",
                         "Giữ như cũ, vì con cần ngủ sớm")},
    "content": {"label": "Trang web, ứng dụng", "path": "applications", "action": "Chỉnh ứng dụng",
                "choices": ("Bố mẹ sẽ xem thử ứng dụng này", "Được, bố mẹ mở cho con",
                            "Ứng dụng này chưa hợp tuổi con")},
    "rule": {"label": "Quy định", "path": "quota", "action": "Chỉnh quy định",
             "choices": ("Cảm ơn con đã nói, bố mẹ sẽ xem lại", "Mình cùng bàn vào tối nay nhé",
                         "Giữ như cũ, con làm bài sớm hơn nhé")},
    "other": {"label": "Chuyện khác", "path": None, "action": None,
              "choices": ("Cảm ơn con đã nói với bố mẹ", "Tối nay mình nói chuyện nhé")},
}


class ChildVoiceError(ValueError):
    """A stable error code that is safe to return to the caller."""


def clean_text(value: object) -> object:
    """One line of plain text: control, format and unassigned characters become spaces."""
    if not isinstance(value, str):
        return value
    kept = (ch if ch in "‍️" or unicodedata.category(ch)[0] != "C" else " " for ch in value)
    return " ".join("".join(kept).split())


NoteText = Annotated[str, BeforeValidator(clean_text), Field(max_length=NOTE_MAX_LENGTH)]


class NotePayload(BaseModel):
    """Optional words sent together with an action; blank means none were written."""

    model_config = ConfigDict(extra="forbid")
    note: NoteText = ""


class OpinionText(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: Annotated[str, BeforeValidator(clean_text), Field(min_length=1, max_length=OPINION_MAX_LENGTH)]


def _known_topic(value: str) -> str:
    if value not in OPINION_TOPICS:
        raise ValueError("unknown opinion topic")
    return value


class NewOpinion(OpinionText):
    topic: Annotated[str, AfterValidator(_known_topic)]


# ---------- Notes on a request ----------
def save_note(
    db: Session, cipher: DataCipher, *, child_id: str, kind: str, ref_id: object, author: str, text: str,
) -> None:
    """Keep the first note of each author; a repeated click or delivery changes nothing."""
    text = clean_text(text)
    if not text:
        return
    ref = str(ref_id)
    if db.scalar(select(RequestNote.id).where(
        RequestNote.kind == kind, RequestNote.ref_id == ref, RequestNote.author == author,
    )) is not None:
        return
    value = cipher.encrypt_text(text[:NOTE_MAX_LENGTH], purpose=_NOTE_PURPOSE)
    db.add(RequestNote(
        child_id=child_id, kind=kind, ref_id=ref, author=author,
        text_ciphertext=value.ciphertext, text_nonce=value.nonce, text_key_id=value.key_id,
    ))
    db.flush()


def request_notes(
    db: Session, cipher: DataCipher, child_id: str, kind: str, ref_ids: Iterable[object],
) -> dict[str, dict[str, str]]:
    """Return ``{ref_id: {"child_note": …, "parent_note": …}}`` for one child's requests."""
    refs = [str(ref) for ref in ref_ids]
    found = {ref: {"child_note": "", "parent_note": ""} for ref in refs}
    if not refs:
        return found
    for row in db.scalars(select(RequestNote).where(
        RequestNote.child_id == child_id, RequestNote.kind == kind, RequestNote.ref_id.in_(refs),
    )):
        found[row.ref_id][f"{row.author}_note"] = cipher.decrypt_text(
            EncryptedValue(row.text_ciphertext, row.text_nonce, row.text_key_id), purpose=_NOTE_PURPOSE,
        )
    return found


def inline_name(recipient: str) -> str:
    """Lower-case family words inside a sentence, but keep real names as written."""
    first = recipient.split(" ", 1)[0].lower()
    return recipient[0].lower() + recipient[1:] if first in {"bố", "mẹ", "ba", "má", "ông", "bà"} else recipient


def with_parent_note(message: str, note: str, recipient: str, *, rejected: bool) -> str:
    """Add the parent's own words, or a neutral hint. Never invent a reason for the parent."""
    if note:
        return f"{message} {recipient} viết: “{note}”"
    return f"{message} Em có thể hỏi trực tiếp {inline_name(recipient)} nhé." if rejected else message


# ---------- Opinions ----------
def _local(value: datetime) -> datetime:
    return (value if value.tzinfo is not None else value.replace(tzinfo=UTC)).astimezone(REPORT_TZ)


def opinions_left_today(db: Session, child_id: str, now: datetime | None = None) -> int:
    today = (now or datetime.now(UTC)).astimezone(REPORT_TZ).date()
    start, end = (
        datetime.combine(day, time.min, tzinfo=REPORT_TZ).astimezone(UTC) for day in (today, today + timedelta(days=1))
    )
    sent = db.scalar(select(func.count()).select_from(ChildOpinion).where(
        ChildOpinion.child_id == child_id, ChildOpinion.created_at >= start, ChildOpinion.created_at < end,
    )) or 0
    return max(0, OPINIONS_PER_DAY - int(sent))


def create_opinion(db: Session, cipher: DataCipher, device: Device, payload: NewOpinion) -> ChildOpinion:
    if opinions_left_today(db, device.child_id) == 0:
        raise ChildVoiceError("daily_opinion_limit")
    value = cipher.encrypt_text(payload.text, purpose=_OPINION_PURPOSE)
    opinion = ChildOpinion(
        child_id=device.child_id, device_id=device.id, topic=payload.topic,
        text_ciphertext=value.ciphertext, text_nonce=value.nonce, text_key_id=value.key_id,
    )
    db.add(opinion)
    db.flush()
    return opinion


def opinion_reply(opinion: ChildOpinion, cipher: DataCipher) -> str:
    if opinion.reply_ciphertext is None:
        return ""
    return cipher.decrypt_text(
        EncryptedValue(opinion.reply_ciphertext, opinion.reply_nonce, opinion.reply_key_id), purpose=_REPLY_PURPOSE,
    )


def opinion_view(opinion: ChildOpinion, cipher: DataCipher) -> dict[str, object]:
    return {
        "id": opinion.id,
        "topic": opinion.topic,
        "topic_label": OPINION_TOPICS[opinion.topic]["label"],
        "text": cipher.decrypt_text(
            EncryptedValue(opinion.text_ciphertext, opinion.text_nonce, opinion.text_key_id), purpose=_OPINION_PURPOSE,
        ),
        "status": opinion.status,
        "reply": opinion_reply(opinion, cipher),
        "when": _local(opinion.created_at).strftime("%H:%M %d/%m/%Y"),
    }


def opinion_views(
    db: Session, cipher: DataCipher, child_id: str, *, only_new: bool = False, limit: int = OPINIONS_SHOWN,
) -> list[dict[str, object]]:
    query = select(ChildOpinion).where(ChildOpinion.child_id == child_id)
    if only_new:
        query = query.where(ChildOpinion.status == "new")
    rows = db.scalars(query.order_by(ChildOpinion.created_at.desc(), ChildOpinion.id).limit(limit))
    return [opinion_view(row, cipher) for row in rows]


def new_opinion_count(db: Session, child_id: str) -> int:
    return int(db.scalar(select(func.count()).select_from(ChildOpinion).where(
        ChildOpinion.child_id == child_id, ChildOpinion.status == "new",
    )) or 0)


def answer_opinion(db: Session, cipher: DataCipher, opinion: ChildOpinion, reply: str | None) -> None:
    """Mark as seen, or store the single reply. A stored reply is never replaced."""
    current = datetime.now(UTC)
    if reply is None:
        if opinion.status == "new":
            opinion.status, opinion.seen_at = "seen", current
        return
    if opinion.status == "replied":
        raise ChildVoiceError("opinion_already_replied")
    value = cipher.encrypt_text(reply, purpose=_REPLY_PURPOSE)
    opinion.reply_ciphertext, opinion.reply_nonce, opinion.reply_key_id = value.ciphertext, value.nonce, value.key_id
    opinion.status, opinion.replied_at = "replied", current
    opinion.seen_at = opinion.seen_at or current
    db.flush()
