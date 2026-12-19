"""WebSocket notification service (Phase 9).

Manages WebSocket connections for real-time notifications:
- New extraction results ready for review
- Placement records approved/rejected
- Gmail polling results
- System alerts
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, Set

from fastapi import WebSocket, WebSocketDisconnect

logger = logging.getLogger("placementsync")


class ConnectionManager:
    """Manages WebSocket connections for authenticated users."""

    def __init__(self) -> None:
        # user_id -> set of WebSocket connections
        self.active_connections: Dict[int, Set[WebSocket]] = {}
        # user_id -> user info
        self.user_info: Dict[int, Dict[str, Any]] = {}

    async def connect(self, websocket: WebSocket, user_id: int, user_info: Dict[str, Any]) -> None:
        await websocket.accept()
        if user_id not in self.active_connections:
            self.active_connections[user_id] = set()
        self.active_connections[user_id].add(websocket)
        self.user_info[user_id] = user_info
        logger.info("WebSocket connected for user %s", user_id)

    def disconnect(self, websocket: WebSocket, user_id: int) -> None:
        if user_id in self.active_connections:
            self.active_connections[user_id].discard(websocket)
            if not self.active_connections[user_id]:
                del self.active_connections[user_id]
            self.user_info.pop(user_id, None)
            logger.info("WebSocket disconnected for user %s", user_id)

    async def send_personal_message(self, message: Dict[str, Any], user_id: int) -> None:
        """Send a message to all connections of a specific user."""
        if user_id not in self.active_connections:
            return
        dead_connections: Set[WebSocket] = set()
        for connection in self.active_connections[user_id]:
            try:
                await connection.send_json(message)
            except Exception:
                dead_connections.add(connection)
        # Clean up dead connections
        for conn in dead_connections:
            self.active_connections[user_id].discard(conn)

    async def broadcast(self, message: Dict[str, Any]) -> None:
        """Send a message to all connected users."""
        for user_id in list(self.active_connections.keys()):
            await self.send_personal_message(message, user_id)

    def get_connected_users(self) -> list[int]:
        """Return list of connected user IDs."""
        return list(self.active_connections.keys())


# Global connection manager instance
manager = ConnectionManager()


async def notify_new_extraction(user_id: int, result_id: int, company: str, student_count: int) -> None:
    """Notify a user that a new extraction result is ready for review."""
    await manager.send_personal_message(
        {
            "type": "new_extraction",
            "result_id": result_id,
            "company": company,
            "student_count": student_count,
            "message": f"New extraction result ready: {company} ({student_count} students)",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
        user_id,
    )


async def notify_approval(user_id: int, record_id: int, company: str, student_name: str) -> None:
    """Notify a user that a placement record was approved."""
    await manager.send_personal_message(
        {
            "type": "record_approved",
            "record_id": record_id,
            "company": company,
            "student_name": student_name,
            "message": f"Placement record approved: {student_name} at {company}",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
        user_id,
    )


async def notify_rejection(user_id: int, result_id: int, company: str) -> None:
    """Notify a user that an extraction result was rejected."""
    await manager.send_personal_message(
        {
            "type": "result_rejected",
            "result_id": result_id,
            "company": company,
            "message": f"Extraction result rejected: {company}",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
        user_id,
    )


async def notify_polling_complete(user_id: int, fetched: int, stored: int, results: int) -> None:
    """Notify a user that automatic email polling completed."""
    await manager.send_personal_message(
        {
            "type": "polling_complete",
            "fetched": fetched,
            "stored": stored,
            "results": results,
            "message": f"Email polling complete: {stored} new emails, {results} results ready",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
        user_id,
    )


async def notify_verification_event(
    event: str, message: str, **details: Any
) -> None:
    """Broadcast a verification-queue event to connected staff clients.

    Sent as a background task right after the database commit, so clients are
    only told about changes that were actually saved.
    """
    await manager.broadcast(
        {
            "type": event,
            "message": message,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **details,
        }
    )


async def notify_system_alert(message: str, level: str = "info") -> None:
    """Send a system alert to all connected users."""
    await manager.broadcast(
        {
            "type": "system_alert",
            "level": level,
            "message": message,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )

