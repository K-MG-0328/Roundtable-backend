"""GET /api/v1/brainstorm/sessions (my crew) 통합 테스트.

- 미인증: 401
- 인증: 자기 user_id 기반 list만 반환
- repository는 monkeypatch로 인메모리 페이크 — 실제 DB 미사용
- get_current_user는 dependency_overrides로 고정 user 반환
"""

from collections.abc import AsyncGenerator
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient

from app.common.auth.dependencies import get_current_user
from app.domains.brainstorm.domain.entity.session import Session
from app.domains.brainstorm.domain.value_object.stage import SessionStatus
from app.domains.user.domain.entity.user import User
from app.infrastructure.database.database import get_db


def _make_session(session_id: str, user_id: str | None, minutes_ago: int) -> Session:
    now = datetime.now(timezone.utc)
    return Session(
        id=session_id,
        question=f"q-{session_id}",
        selected_role_ids=["proposer", "synthesizer"],
        status=SessionStatus.COMPLETED,
        current_stage=None,
        synthesis=None,
        error_message=None,
        created_at=now - timedelta(minutes=minutes_ago),
        expires_at=now + timedelta(hours=24),
        user_id=user_id,
    )


@pytest.fixture
async def app_client() -> AsyncGenerator[tuple[AsyncClient, object], None]:
    from main import app

    async def stub_db() -> AsyncGenerator[AsyncMock, None]:
        yield AsyncMock()

    app.dependency_overrides[get_db] = stub_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            yield c, app
    finally:
        app.dependency_overrides.pop(get_db, None)


async def test_list_my_sessions_rejects_anonymous(
    app_client: tuple[AsyncClient, object],
) -> None:
    client, _ = app_client
    response = await client.get("/api/v1/brainstorm/sessions")
    assert response.status_code == 401


async def test_list_my_sessions_returns_user_sessions(
    app_client: tuple[AsyncClient, object],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, app = app_client
    fake_user = User(
        id="user-1",
        provider="kakao",
        provider_user_id="kakao-1",
        email="alice@kakao.com",
        nickname="Alice",
        created_at=datetime.now(timezone.utc),
    )

    async def fake_current_user() -> User:
        return fake_user

    app.dependency_overrides[get_current_user] = fake_current_user  # type: ignore[attr-defined]

    own = [_make_session("s1", "user-1", 10), _make_session("s2", "user-1", 5)]
    other = [_make_session("s3", "user-2", 1)]

    async def fake_list_by_user(
        self: object, user_id: str, limit: int, cursor: str | None
    ) -> tuple[list[Session], str | None]:
        sessions = [s for s in own + other if s.user_id == user_id]
        return sessions[:limit], None

    monkeypatch.setattr(
        "app.domains.brainstorm.adapter.outbound.persistence."
        "session_repository.SessionRepository.list_by_user",
        fake_list_by_user,
    )

    try:
        response = await client.get(
            "/api/v1/brainstorm/sessions",
            headers={"Authorization": "Bearer fake-token"},
        )
        assert response.status_code == 200
        data = response.json()["data"]
        assert {item["id"] for item in data["items"]} == {"s1", "s2"}
        assert data["next_cursor"] is None
    finally:
        app.dependency_overrides.pop(get_current_user, None)  # type: ignore[attr-defined]
