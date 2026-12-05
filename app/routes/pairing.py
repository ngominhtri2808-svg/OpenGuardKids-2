"""Parent-authenticated pairing code endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database_dependencies import get_db
from app.models import AuthSession
from app.schemas.pairing import (
    PairingCodeIssueRequest,
    PairingCodeIssueResponse,
    PairingConsentResponse,
)
from app.security.authorization import Action, Principal, Role, require_action
from app.security.csrf import require_csrf
from app.services.pairing_codes import (
    CONSENT_STATEMENT,
    CONSENT_STATEMENT_VERSION,
    ChildNotOwnedByParent,
    PairingConsentRequired,
    issue_pairing_code,
)

router = APIRouter(tags=["pairing"])
_require_parent_csrf = require_csrf(get_db)


def get_parent_principal(
    auth_session: AuthSession = Depends(_require_parent_csrf),
) -> Principal:
    return Principal(subject_id=auth_session.parent_id, role=Role.PARENT)


_require_pairing_permission = require_action(
    Action.PAIRING_CODE_CREATE,
    get_parent_principal,
    target_child_param=None,
)


@router.get("/enroll/consent", response_model=PairingConsentResponse)
def get_pairing_consent_statement() -> PairingConsentResponse:
    """Return the exact versioned consent text the parent must acknowledge."""
    return PairingConsentResponse(
        version=CONSENT_STATEMENT_VERSION,
        statement=CONSENT_STATEMENT,
    )


@router.post(
    "/enroll/codes",
    status_code=status.HTTP_201_CREATED,
    response_model=PairingCodeIssueResponse,
)
def create_pairing_code(
    payload: PairingCodeIssueRequest,
    db: Session = Depends(get_db),
    parent: Principal = Depends(_require_pairing_permission),
) -> PairingCodeIssueResponse:
    """Create one short-lived code for a child owned by the authenticated parent."""
    try:
        issued = issue_pairing_code(
            db,
            parent_id=parent.subject_id,
            child_id=payload.child_id,
            consent_confirmed=payload.consent_confirmed,
            consent_statement_version=payload.consent_statement_version,
        )
    except PairingConsentRequired as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="consent_required") from exc
    except ChildNotOwnedByParent as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="child_not_found") from exc

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    return PairingCodeIssueResponse(
        pairing_code_id=issued.record.id,
        code=issued.code,
        created_at=issued.record.created_at,
        expires_at=issued.record.expires_at,
        consent_statement_version=issued.consent.statement_version,
    )
