"""get_db phải commit trước khi response được gửi, và chỉ mở một session mỗi request."""

from typing import Annotated
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import Depends, FastAPI
from httpx import ASGITransport, AsyncClient

from app.core import dependencies
from app.core.dependencies import (
    get_current_user,
    get_optional_current_user,
    get_service,
)
from app.core.exceptions import register_exception_handlers
from app.db import session as db_session
from app.db.models import User


class DummyService:
    def __init__(self, db):
        self.db = db


class FakeSession:
    def __init__(self, events: list[str], fail: bool):
        self.events, self.fail = events, fail

    async def __aenter__(self):
        self.events.append("open")
        return self

    async def __aexit__(self, *_):
        return None

    async def commit(self):
        if self.fail:
            raise RuntimeError("commit lỗi")
        self.events.append("commit")

    async def rollback(self):
        self.events.append("rollback")

    async def close(self):
        return None


async def _post(monkeypatch, *, fail: bool):
    events: list[str] = []
    monkeypatch.setattr(
        db_session, "async_session_maker", lambda: FakeSession(events, fail)
    )
    monkeypatch.setattr(
        dependencies, "decode_token", lambda _: {"sub": str(uuid4())}
    )
    monkeypatch.setattr(
        dependencies.UserRepository,
        "get_by_id",
        AsyncMock(return_value=User(is_active=True)),
    )
    app = FastAPI()
    register_exception_handlers(app)

    @app.post("/things", status_code=201)
    async def create(
        service: Annotated[DummyService, Depends(get_service(DummyService))],
        user: Annotated[User, Depends(get_current_user)],
        viewer: Annotated[User | None, Depends(get_optional_current_user)],
    ):
        return {"ok": True}

    async def recording_app(scope, receive, send):
        async def record(message):
            if message["type"] == "http.response.start":
                events.append("response")
            await send(message)

        await app(scope, receive, record)

    transport = ASGITransport(app=recording_app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/things", headers={"Authorization": "Bearer x"})
    return response, events


async def test_commit_runs_before_response_with_single_session(monkeypatch):
    response, events = await _post(monkeypatch, fail=False)
    assert response.status_code == 201
    assert events == ["open", "commit", "response"]


async def test_commit_failure_returns_500(monkeypatch):
    response, events = await _post(monkeypatch, fail=True)
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_SERVER_ERROR"
    assert events == ["open", "rollback", "response"]


@pytest.mark.parametrize(
    "query", [{"page": 10**18}, {"page": 1_000_001}, {"keyword": "a\x00b"}]
)
async def test_bad_list_query_returns_422(client, query):
    for path in ("/api/v1/categories", "/api/v1/locations"):
        response = await client.get(path, params=query)
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"
