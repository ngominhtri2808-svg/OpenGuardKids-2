"""The child's optional notes and opinions, and the parent's answers to them."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import AwareDatetime
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database_dependencies import get_db
from app.models import AuthSession, ChildOpinion, UsageEvent
from app.repositories import get_child_for_parent
from app.routes.reward_tasks import _bearer, _device, _parent_csrf, _parent_transport, _same_origin, _templates
from app.security.data_cipher import CiphertextIntegrityError, DataCipher, EncryptedValue
from app.security.sessions import SESSION_COOKIE_NAME, get_active_session, issue_csrf_token
from app.services.child_voice import (
    OPINION_TOPICS,
    ChildVoiceError,
    NewOpinion,
    NotePayload,
    OpinionText,
    answer_opinion,
    create_opinion,
    opinion_view,
    opinion_views,
    opinions_left_today,
    save_note,
)

router = APIRouter(tags=["child voice"])


class ExtraTimeNote(NotePayload):
    """``ts`` is the time inside the extra-time event this device sent before."""

    ts: AwareDatetime


def _cipher() -> DataCipher:
    try:
        return DataCipher.from_environment()
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="child_voice_unavailable") from exc


# ---------- Device ----------
@router.post("/device/extra-time-notes", status_code=204)
def add_extra_time_note(
    payload: ExtraTimeNote,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> Response:
    """Attach the child's words to an extra-time request; the seven-field event stays unchanged."""
    device = _device(credentials, db)
    event_id = db.scalar(select(UsageEvent.id).where(
        UsageEvent.device_id == device.id,
        UsageEvent.child_id == device.child_id,
        UsageEvent.event_type == "unlock_request",
        UsageEvent.ts == payload.ts,
    ))
    if event_id is None:
        raise HTTPException(status_code=404, detail="request_not_found")
    save_note(db, _cipher(), child_id=device.child_id, kind="extra_time", ref_id=event_id, author="child",
              text=payload.note)
    db.commit()
    return Response(status_code=204)


@router.get("/device/opinions")
def list_device_opinions(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer), db: Session = Depends(get_db),
) -> dict[str, object]:
    device = _device(credentials, db)
    try:
        return {"opinions": opinion_views(db, _cipher(), device.child_id),
                "left": opinions_left_today(db, device.child_id)}
    except CiphertextIntegrityError as exc:
        raise HTTPException(status_code=503, detail="child_voice_unavailable") from exc


@router.post("/device/opinions", status_code=201)
def send_device_opinion(
    payload: NewOpinion,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Store words the child chose to send. No rule changes."""
    device = _device(credentials, db)
    cipher = _cipher()
    try:
        view = opinion_view(create_opinion(db, cipher, device, payload), cipher)
    except ChildVoiceError as exc:
        db.rollback()
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    db.commit()
    return view


# ---------- Parent ----------
def _owned_opinion(db: Session, parent_id: str, child_id: str, opinion_id: str) -> ChildOpinion:
    if get_child_for_parent(db, parent_id, child_id) is None:
        raise HTTPException(status_code=404, detail="child_not_found")
    opinion = db.scalar(select(ChildOpinion).where(ChildOpinion.id == opinion_id, ChildOpinion.child_id == child_id))
    if opinion is None:
        raise HTTPException(status_code=404, detail="opinion_not_found")
    return opinion


@router.get("/parent/children/{child_id}/opinions", response_class=HTMLResponse, include_in_schema=False)
def parent_opinions_page(child_id: str, request: Request, db: Session = Depends(get_db)) -> Response:
    _parent_transport(request)
    session = get_active_session(db, request.cookies.get(SESSION_COOKIE_NAME, ""))
    if session is None:
        return RedirectResponse("/auth/login", status_code=303)
    child = get_child_for_parent(db, session.parent_id, child_id)
    if child is None:
        raise HTTPException(status_code=404, detail="child_not_found")
    cipher = _cipher()
    try:
        name = cipher.decrypt_text(
            EncryptedValue(child.display_name_ciphertext, child.display_name_nonce, child.display_name_key_id),
            purpose="children.display_name",
        )
        opinions = opinion_views(db, cipher, child_id, limit=100)
    except CiphertextIntegrityError as exc:
        raise HTTPException(status_code=503, detail="child_voice_unavailable") from exc
    response = _templates.TemplateResponse(
        request=request, name="parent_opinions.html",
        context={"child_id": child_id, "child_name": name, "opinions": opinions, "opinion_topics": OPINION_TOPICS,
                 "csrf_token": issue_csrf_token(db, session)},
    )
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return response


@router.post("/parent/children/{child_id}/opinions/{opinion_id}/seen")
def mark_opinion_seen(
    child_id: str, opinion_id: str, request: Request,
    session: AuthSession = Depends(_parent_csrf), db: Session = Depends(get_db),
) -> dict[str, str]:
    _parent_transport(request)
    _same_origin(request)
    opinion = _owned_opinion(db, session.parent_id, child_id, opinion_id)
    answer_opinion(db, _cipher(), opinion, None)
    status = opinion.status
    db.commit()
    return {"status": status}


@router.post("/parent/children/{child_id}/opinions/{opinion_id}/reply")
def reply_to_opinion(
    child_id: str, opinion_id: str, payload: OpinionText, request: Request,
    session: AuthSession = Depends(_parent_csrf), db: Session = Depends(get_db),
) -> dict[str, str]:
    _parent_transport(request)
    _same_origin(request)
    opinion = _owned_opinion(db, session.parent_id, child_id, opinion_id)
    try:
        answer_opinion(db, _cipher(), opinion, payload.text)
    except ChildVoiceError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    db.commit()
    return {"status": "replied", "reply": payload.text}
