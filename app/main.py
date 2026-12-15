"""Small, transparent API starting point for the OpenGuard Kids prototype."""

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from app.routes.pairing import router as pairing_router
from app.routes.enrollment import router as enrollment_router
from app.routes.heartbeat import router as heartbeat_router
from app.routes.policies import router as policies_router
from app.routes.commands import router as commands_router
from app.routes.events import router as events_router
from app.routes.false_block_reports import router as false_block_reports_router
from app.routes.request_responses import router as request_responses_router
from app.routes.device_tokens import router as device_tokens_router
from app.routes.auth import router as auth_router
from app.routes.admin import router as admin_router
from app.routes.parent_policies import router as parent_policies_router
from app.routes.parent_usage_reports import router as parent_usage_reports_router
from app.routes.parent_audit import router as parent_audit_router
from app.routes.child_view import router as child_view_router
from app.routes.child_voice import router as child_voice_router
from app.routes.parent_deletion import router as parent_deletion_router
from app.routes.exit_codes import router as exit_codes_router
from app.routes.reward_tasks import router as reward_tasks_router
from app.routes.install_guide import router as install_guide_router
from app.routes.parent_totp import router as parent_totp_router
from app.deployment import api_docs_settings, install_production_guard
from app.security.rate_limit import IPRateLimitMiddleware
from app.database_dependencies import _session_factory
from app.services.retention import RETENTION_INTERVAL_SECONDS, purge_expired_history


_logger = logging.getLogger(__name__)


def _run_retention_once() -> None:
    session = _session_factory()()
    try:
        counts = purge_expired_history(session)
        removed = sum(counts.values())
        _logger.info("90-day retention completed; removed=%d by table=%s", removed, counts)
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


async def _retention_worker() -> None:
    while True:
        try:
            await asyncio.to_thread(_run_retention_once)
        except Exception:
            _logger.exception("90-day retention run failed; it will retry in 24 hours")
        await asyncio.sleep(RETENTION_INTERVAL_SECONDS)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    retention_task = asyncio.create_task(_retention_worker(), name="openguard-90-day-retention")
    try:
        yield
    finally:
        retention_task.cancel()
        try:
            await retention_task
        except asyncio.CancelledError:
            pass

app = FastAPI(
    title="OpenGuard Kids",
    description="Learning prototype API; it does not monitor a device.",
    version="0.1.0",
    lifespan=lifespan,
    **api_docs_settings(),
)
app.mount(
    "/static",
    StaticFiles(directory=str(Path(__file__).resolve().parent.parent / "static")),
    name="static",
)
app.add_middleware(
    IPRateLimitMiddleware,
    general_limit=120,
    auth_limit=30,
    window_seconds=60,
)
install_production_guard(app)
app.include_router(pairing_router)
app.include_router(enrollment_router)
app.include_router(heartbeat_router)
app.include_router(policies_router)
app.include_router(commands_router)
app.include_router(events_router)
app.include_router(false_block_reports_router)
app.include_router(request_responses_router)
app.include_router(device_tokens_router)
app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(parent_policies_router)
app.include_router(parent_usage_reports_router)
app.include_router(parent_audit_router)
app.include_router(child_view_router)
app.include_router(child_voice_router)
app.include_router(parent_deletion_router)
app.include_router(reward_tasks_router)
app.include_router(exit_codes_router)
app.include_router(parent_totp_router)
app.include_router(install_guide_router)


@app.get("/", include_in_schema=False)
def home() -> RedirectResponse:
    """Open the parent dashboard, which asks for sign-in when needed."""
    return RedirectResponse("/parent/dashboard", status_code=303)


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    """Report whether this API process is responding."""
    return {
        "status": "ok",
        "service": "openguard-kids-api",
        "time_utc": datetime.now(timezone.utc).isoformat(),
    }
