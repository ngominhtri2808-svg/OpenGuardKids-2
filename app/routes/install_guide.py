"""How a parent gets the Windows agent onto the child's computer.

The parent page needs a session and holds what must be trusted: the address, the
certificate code and the pairing code. ``/install`` is public, so nobody signs in as
the parent on the child's computer; it serves only public files.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database_dependencies import get_db
from app.deployment import install_template_globals
from app.repositories import get_child_for_parent
from app.routes.reward_tasks import _parent_transport
from app.security.data_cipher import CiphertextIntegrityError, DataCipher, EncryptedValue
from app.security.sessions import SESSION_COOKIE_NAME, get_active_session, issue_csrf_token
from app.services.installer_download import InstallerUnavailable, build_installer_zip, installer_details, installer_name

router = APIRouter(tags=["install guide"])
_templates = Jinja2Templates(directory=str(Path(__file__).resolve().parents[2] / "templates"))
install_template_globals(_templates)


def _details() -> dict[str, str] | None:
    try:
        return installer_details()
    except InstallerUnavailable:
        return None


@router.get("/parent/children/{child_id}/install", response_class=HTMLResponse, include_in_schema=False)
def parent_install_page(child_id: str, request: Request, db: Session = Depends(get_db)) -> Response:
    _parent_transport(request)
    session = get_active_session(db, request.cookies.get(SESSION_COOKIE_NAME, ""))
    if session is None:
        return RedirectResponse("/auth/login", status_code=status.HTTP_303_SEE_OTHER)
    child = get_child_for_parent(db, session.parent_id, child_id)
    if child is None:
        raise HTTPException(status_code=404, detail="child_not_found")
    try:
        child_name = DataCipher.from_environment().decrypt_text(
            EncryptedValue(child.display_name_ciphertext, child.display_name_nonce, child.display_name_key_id),
            purpose="children.display_name",
        )
    except (RuntimeError, ValueError, CiphertextIntegrityError) as exc:
        raise HTTPException(status_code=503, detail="child_name_unavailable") from exc
    csrf_token = issue_csrf_token(db, session)
    db.commit()
    return _templates.TemplateResponse(
        request=request,
        name="parent_install.html",
        context={
            "child_id": child_id,
            "child_name": child_name,
            "csrf_token": csrf_token,
            "origin": str(request.base_url).rstrip("/"),
            "details": _details(),
            "installer_name": installer_name(),
        },
        headers={"Cache-Control": "no-store"},
    )


@router.get("/install", response_class=HTMLResponse, include_in_schema=False)
def child_computer_page(request: Request) -> Response:
    _parent_transport(request)
    return _templates.TemplateResponse(
        request=request,
        name="install_download.html",
        context={"available": _details() is not None, "installer_name": installer_name()},
        headers={"Cache-Control": "no-store"},
    )


@router.get("/install/OpenGuardKids-Setup.zip", include_in_schema=False)
def download_installer(request: Request) -> Response:
    _parent_transport(request)
    try:
        package = build_installer_zip()
    except InstallerUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return Response(
        package,
        media_type="application/zip",
        headers={
            "Content-Disposition": 'attachment; filename="OpenGuardKids-Setup.zip"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
