"""Notification routes: durable inbox REST API plus the live WebSocket (Phase 26).

Staff and students share the inbox endpoints. ``AnyUser`` resolves either token
type and every query is scoped to the caller's own recipient column, so a
student token can never read or mark a staff notification (or another
student's). The WebSocket remains staff-only; students pick up new entries when
the portal polls the REST endpoints.

Endpoints:
    GET    /api/notifications                    - List my notifications (filter by category/unread)
    GET    /api/notifications/unread-count       - Unread counter
    POST   /api/notifications/{id}/read          - Mark one as read
    POST   /api/notifications/{id}/unread        - Mark one as unread
    POST   /api/notifications/read-all           - Mark every unread entry as read
    DELETE /api/notifications/read               - Delete my read entries
    POST   /api/notifications/reminders/run      - Run the reminder scan (officer)
    WS     /api/notifications/ws                 - Real-time staff events
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from jose import JWTError, jwt
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import Actor, AnyUser, PlacementOfficerUser
from app.core.config import settings
from app.core.database import get_db
from app.core.logging import logger
from app.models.notification import Notification
from app.models.user import User
from app.services.notification_service.service import manager
from app.services.notification_service.store import (
    mark_read,
    mark_unread,
    serialize_notification,
)
from app.services.reminder_service import generate_reminders

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


# ---------------------------------------------------------------------------
# REST inbox
# ---------------------------------------------------------------------------


def _scoped_query(db: Session, actor: Actor):
    query = db.query(Notification)
    if actor.is_student:
        return query.filter(Notification.recipient_student_id == actor.user.id)
    return query.filter(Notification.recipient_user_id == actor.user.id)


@router.get("", summary="List my notifications (staff or student)")
def list_notifications(
    current_user: AnyUser,
    unread_only: bool = Query(False),
    category: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    query = _scoped_query(db, current_user)
    if unread_only:
        query = query.filter(Notification.is_read.is_(False))
    if category:
        query = query.filter(Notification.category == category.strip().lower())
    rows = (
        query.order_by(Notification.created_at.desc(), Notification.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [serialize_notification(row) for row in rows]


@router.get("/unread-count", summary="Count my unread notifications")
def unread_count(
    current_user: AnyUser,
    db: Session = Depends(get_db),
) -> dict[str, int]:
    count = (
        _scoped_query(db, current_user)
        .filter(Notification.is_read.is_(False))
        .with_entities(func.count(Notification.id))
        .scalar()
    )
    return {"unread": int(count or 0)}


@router.post("/read-all", summary="Mark all of my notifications as read")
def mark_all_read(
    current_user: AnyUser,
    db: Session = Depends(get_db),
) -> dict[str, int]:
    updated = (
        _scoped_query(db, current_user)
        .filter(Notification.is_read.is_(False))
        .update(
            {
                Notification.is_read: True,
                Notification.read_at: datetime.now(timezone.utc),
            },
            synchronize_session=False,
        )
    )
    db.commit()
    return {"updated": int(updated or 0), "unread": 0}


@router.post(
    "/reminders/run",
    summary="Run the offer/drive deadline reminder scan now (placement officer only)",
)
def run_reminders(
    current_user: PlacementOfficerUser,
    as_of: datetime | None = Query(
        None,
        description=(
            "Evaluate deadlines against this timestamp instead of now "
            "(ISO 8601; useful for testing and back-dated previews)"
        ),
    ),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    summary = generate_reminders(db, as_of=as_of)
    db.commit()
    logger.info(
        "Reminder scan by %s: created=%d (offers=%d, drives=%d)",
        current_user.username,
        summary["created"],
        summary["offer_reminders"],
        summary["drive_reminders"],
    )
    return summary


@router.post("/{notification_id}/read", summary="Mark one of my notifications as read")
def mark_notification_read(
    current_user: AnyUser,
    notification_id: int,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    notification = (
        _scoped_query(db, current_user)
        .filter(Notification.id == notification_id)
        .first()
    )
    if notification is None:
        raise HTTPException(status_code=404, detail="Notification not found")
    mark_read(notification)
    db.commit()
    db.refresh(notification)
    return serialize_notification(notification)


@router.post(
    "/{notification_id}/unread",
    summary="Mark one of my notifications as unread",
)
def mark_notification_unread(
    current_user: AnyUser,
    notification_id: int,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    notification = (
        _scoped_query(db, current_user)
        .filter(Notification.id == notification_id)
        .first()
    )
    if notification is None:
        raise HTTPException(status_code=404, detail="Notification not found")
    mark_unread(notification)
    db.commit()
    db.refresh(notification)
    return serialize_notification(notification)


@router.delete("/read", summary="Delete all of my read notifications")
def clear_read_notifications(
    current_user: AnyUser,
    db: Session = Depends(get_db),
) -> dict[str, int]:
    deleted = (
        _scoped_query(db, current_user)
        .filter(Notification.is_read.is_(True))
        .delete(synchronize_session=False)
    )
    db.commit()
    unread = (
        _scoped_query(db, current_user)
        .filter(Notification.is_read.is_(False))
        .with_entities(func.count(Notification.id))
        .scalar()
    )
    return {"deleted": int(deleted or 0), "unread": int(unread or 0)}


# ---------------------------------------------------------------------------
# WebSocket (staff real-time events)
# ---------------------------------------------------------------------------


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
                    # Client-side inbox updates go through the REST endpoint;
                    # acknowledge old clients without touching the database.
                    notification_id = msg.get("notification_id")
                    logger.info("User %d marked notification %s as read", user.id, notification_id)
            except json.JSONDecodeError:
                await websocket.send_json({"type": "error", "message": "Invalid JSON"})
    except WebSocketDisconnect:
        manager.disconnect(websocket, user.id)
    except Exception as exc:
        logger.exception("WebSocket error for user %s: %s", user.id, exc)
        manager.disconnect(websocket, user.id)
