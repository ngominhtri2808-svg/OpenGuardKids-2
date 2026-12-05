"""Small, transparent API starting point for the OpenGuard Kids prototype."""

from datetime import datetime, timezone

from fastapi import FastAPI

from app.routes.pairing import router as pairing_router
from app.routes.enrollment import router as enrollment_router
from app.routes.heartbeat import router as heartbeat_router
from app.routes.policies import router as policies_router
from app.routes.commands import router as commands_router
from app.routes.events import router as events_router
from app.routes.auth import router as auth_router
from app.routes.parent_policies import router as parent_policies_router
from app.security.rate_limit import IPRateLimitMiddleware

app = FastAPI(
    title="OpenGuard Kids",
    description="Learning prototype API; it does not monitor a device.",
    version="0.1.0",
)
app.add_middleware(
    IPRateLimitMiddleware,
    general_limit=120,
    auth_limit=30,
    window_seconds=60,
)
app.include_router(pairing_router)
app.include_router(enrollment_router)
app.include_router(heartbeat_router)
app.include_router(policies_router)
app.include_router(commands_router)
app.include_router(events_router)
app.include_router(auth_router)
app.include_router(parent_policies_router)


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    """Report whether this API process is responding."""
    return {
        "status": "ok",
        "service": "openguard-kids-api",
        "time_utc": datetime.now(timezone.utc).isoformat(),
    }
