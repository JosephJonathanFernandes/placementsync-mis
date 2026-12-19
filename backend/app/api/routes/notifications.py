"""WebSocket notification routes (Phase 9).

WebSocket endpoint for real-time notifications:
- New extraction results ready for review
- Placement records approved/rejected
- Gmail polling results
- System alerts
"""

from __future__ import annotations

import json
from typing import Dict, Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, Query
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.logging import logger
from app.models.user import User
from app.services.notification_service.service import manager

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


def _decode_ws_token(token: str | None) -> int | None:
    """Return the user id from a WebSocket query token, or None if invalid."""
    if not token:
        return None
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    except JWTError:
        return None
    user_id = payload.get("user_id")
    return user_id if isinstance(user_id, int) else None


def get_current_user_ws(
    websocket: WebSocket,
    token: str | None,
    db: Session,
) -> User | None:
    """Authenticate a WebSocket connection using the JWT query parameter.

    Rejected handshakes are closed before accepting (a denial), so an
    unauthenticated socket never reaches the connection manager.
    """
    user_id = _decode_ws_token(token)
    if user_id is None:
        return None
    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        return None
    return user


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    token: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> None:
    """WebSocket endpoint for real-time notifications."""
    user = get_current_user_ws(websocket, token, db)
    if user is None:
        await websocket.close(code=4001, reason="Invalid or inactive user token")
        return

    await manager.connect(websocket, user.id, {"username": user.username, "role": user.role})
    try:
        while True:
            # Keep connection alive and handle incoming messages
            data = await websocket.receive_text()
            try:
                msg = json.loads(data)
                msg_type = msg.get("type", "")
                if msg_type == "ping":
                    await websocket.send_json({"type": "pong"})
                elif msg_type == "mark_read":
                    # Mark notification as read
                    notification_id = msg.get("notification_id")
                    logger.info("User %d marked notification %s as read", user.id, notification_id)
            except json.JSONDecodeError:
                await websocket.send_json({"type": "error", "message": "Invalid JSON"})
    except WebSocketDisconnect:
        manager.disconnect(websocket, user.id)
    except Exception as exc:
        logger.exception("WebSocket error for user %s: %s", user.id, exc)
        manager.disconnect(websocket, user.id)
