"""WebSocket notification endpoint checks.

Regression coverage for a handshake crash: the route used to inject
``get_session_factory`` (the sessionmaker) as its DB dependency, so every
connection failed with HTTP 500 and the UI showed "reconnecting" forever.
"""

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.main import app


def _token(client) -> str:
    header = client.headers.get("Authorization", "")
    assert header.startswith("Bearer ")
    return header.split(" ", 1)[1]


def test_ws_connects_and_answers_ping(client):
    token = _token(client)
    with client.websocket_connect(f"/api/notifications/ws?token={token}") as ws:
        ws.send_json({"type": "ping"})
        assert ws.receive_json() == {"type": "pong"}


def test_ws_rejects_missing_or_invalid_token(client):
    anonymous = TestClient(app)
    for url in (
        "/api/notifications/ws",
        "/api/notifications/ws?token=not-a-jwt",
    ):
        with pytest.raises(WebSocketDisconnect) as exc:
            with anonymous.websocket_connect(url):
                pass
        assert exc.value.code == 4001
