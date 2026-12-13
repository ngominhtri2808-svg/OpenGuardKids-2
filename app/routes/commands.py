"""Authenticated WebSocket delivery and acknowledgement for emergency commands."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Response, WebSocket, WebSocketDisconnect
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.config import device_token_signing_key_from_environment
from app.database_dependencies import get_db
from app.schemas.commands import CommandAckFrame, CommandAckMessage, CommandAckRequest
from app.security.device_tokens import (
    DeviceTokenError,
    access_token_expires_at,
    validate_access_token,
)
from app.services.commands import (
    COMMAND_POLL_INTERVAL_SECONDS,
    CommandAckConflict,
    CommandDeviceUnavailable,
    CommandNotFound,
    acknowledge_command,
    pending_commands_for_device,
)


router = APIRouter(tags=["agent commands"])


def _bearer_from_websocket(websocket: WebSocket) -> str | None:
    authorization = websocket.headers.get("authorization", "")
    scheme, separator, token = authorization.partition(" ")
    if not separator or scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


@router.websocket("/commands/ws")
async def command_websocket(
    websocket: WebSocket,
    db: Session = Depends(get_db),
) -> None:
    """Push durable, unexpired commands to the device authenticated by bearer token."""
    token = _bearer_from_websocket(websocket)
    if token is None:
        await websocket.close(code=1008, reason="device_authentication_required")
        return
    try:
        signing_key = device_token_signing_key_from_environment()
        device_id = validate_access_token(db, token, signing_key)
        token_expiry = access_token_expires_at(token, signing_key)
    except (RuntimeError, ValueError, DeviceTokenError):
        await websocket.close(code=1008, reason="invalid_device_token")
        return

    try:
        db.commit()
        await websocket.accept()
        in_flight = None
        while True:
            now = datetime.now(timezone.utc)
            if token_expiry <= now:
                await websocket.close(code=1008, reason="device_token_expired")
                return

            if in_flight is not None and in_flight.expires_at <= now:
                await websocket.close(code=1008, reason="command_expired")
                return
            if in_flight is None:
                commands = pending_commands_for_device(db, device_id=device_id, now=now)
                db.commit()
                if commands:
                    # Each delivery completes its two acknowledgements before the next frame.
                    in_flight = commands[0]
                    await websocket.send_json(in_flight.model_dump(mode="json"))

            timeout = min(
                COMMAND_POLL_INTERVAL_SECONDS,
                max(0.01, (token_expiry - datetime.now(timezone.utc)).total_seconds()),
            )
            try:
                incoming = await asyncio.wait_for(websocket.receive_json(), timeout=timeout)
            except TimeoutError:
                continue
            except (ValueError, TypeError):
                await websocket.send_json({"type": "error", "code": "invalid_ack"})
                continue

            try:
                ack = CommandAckFrame.model_validate(incoming)
                result = acknowledge_command(
                    db,
                    device_id=device_id,
                    command_id=ack.command_id,
                    status=ack.status,
                )
                db.commit()
            except ValidationError:
                db.rollback()
                await websocket.send_json({"type": "error", "code": "invalid_ack"})
                continue
            except CommandNotFound:
                db.rollback()
                await websocket.send_json({"type": "error", "code": "command_not_found"})
                continue
            except CommandDeviceUnavailable:
                db.rollback()
                await websocket.close(code=1008, reason="device_unavailable")
                return
            except CommandAckConflict:
                db.rollback()
                await websocket.send_json({"type": "error", "code": "ack_conflict"})
                continue

            if result.expired:
                await websocket.send_json(
                    {"type": "error", "code": "command_expired", "command_id": ack.command_id}
                )
                if in_flight is not None and in_flight.command_id == ack.command_id:
                    in_flight = None
                continue
            await websocket.send_json(
                CommandAckMessage(command_id=ack.command_id, status=ack.status).model_dump(mode="json")
            )
            if in_flight is not None and in_flight.command_id == ack.command_id and ack.status != "received":
                in_flight = None
    except WebSocketDisconnect:
        db.rollback()
    except Exception:
        db.rollback()
        try:
            await websocket.close(code=1011, reason="command_channel_error")
        except RuntimeError:
            pass


@router.post("/commands/{command_id}/ack", status_code=204)
def acknowledge_command_http(
    command_id: str,
    payload: CommandAckRequest,
    authorization: str | None = Header(default=None, alias="Authorization"),
    db: Session = Depends(get_db),
) -> Response:
    """HTTP fallback for idempotent command acknowledgements."""
    if not authorization:
        raise HTTPException(
            status_code=401,
            detail="device_authentication_required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    scheme, separator, token = authorization.partition(" ")
    if not separator or scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(
            status_code=401,
            detail="device_authentication_required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        signing_key = device_token_signing_key_from_environment()
        device_id = validate_access_token(db, token.strip(), signing_key)
    except (RuntimeError, ValueError, DeviceTokenError) as exc:
        raise HTTPException(status_code=401, detail="invalid_device_token") from exc

    try:
        result = acknowledge_command(
            db,
            device_id=device_id,
            command_id=command_id,
            status=payload.status,
        )
        db.commit()
    except CommandDeviceUnavailable as exc:
        db.rollback()
        raise HTTPException(status_code=401, detail="device_unavailable") from exc
    except CommandNotFound as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail="command_not_found") from exc
    except CommandAckConflict as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="ack_conflict") from exc
    if result.expired:
        raise HTTPException(status_code=409, detail="command_expired")
    return Response(status_code=204)
