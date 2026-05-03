"""Brainstorm 라우터 통합 테스트.

DB 세션 의존성과 BackgroundTasks의 백그라운드 파이프라인을 모킹한 채로
라우터 → 유스케이스 → BaseResponse/AppException 핸들러 wiring을 검증한다.

전략:
- get_db는 AsyncMock을 yield하는 스텁으로 오버라이드 (실제 메서드 호출 없으면 OK)
- POST 정상 케이스에서 Repository.save를 패치해 가짜 Session 반환
- GET 404/410은 Repository.get을 패치해 None / 만료된 Session 반환
- _run_pipeline_in_background는 no-op 패치 (POST 정상 케이스 한정)
"""

from collections.abc import AsyncGenerator
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import pytest
from httpx import AsyncClient

from app.domains.brainstorm.domain.entity.session import Session
from app.domains.brainstorm.domain.value_object.stage import SessionStatus
from app.infrastructure.database.database import get_db


@pytest.fixture
async def client_with_mocked_db() -> AsyncGenerator[AsyncClient, None]:
    """get_db만 AsyncMock으로 오버라이드한 ASGI 클라이언트."""
    from httpx import ASGITransport

    from main import app

    async def stub_db() -> AsyncGenerator[AsyncMock, None]:
        yield AsyncMock()

    app.dependency_overrides[get_db] = stub_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            yield c
    finally:
        app.dependency_overrides.pop(get_db, None)


# ---------- POST /sessions: 검증 에러 ----------


async def test_post_session_rejects_empty_question(
    client_with_mocked_db: AsyncClient,
) -> None:
    response = await client_with_mocked_db.post(
        "/api/v1/brainstorm/sessions",
        json={"question": "   ", "selected_role_ids": ["proposer"]},
    )
    # AppException(400) → global handler → BaseResponse.fail
    assert response.status_code == 400
    body = response.json()
    assert body["success"] is False


async def test_post_session_rejects_unknown_role(
    client_with_mocked_db: AsyncClient,
) -> None:
    response = await client_with_mocked_db.post(
        "/api/v1/brainstorm/sessions",
        json={"question": "질문", "selected_role_ids": ["does_not_exist"]},
    )
    assert response.status_code == 400


async def test_post_session_rejects_synthesizer_only(
    client_with_mocked_db: AsyncClient,
) -> None:
    response = await client_with_mocked_db.post(
        "/api/v1/brainstorm/sessions",
        json={"question": "질문", "selected_role_ids": ["synthesizer"]},
    )
    assert response.status_code == 400


# ---------- POST /sessions: 정상 케이스 ----------


async def test_post_session_returns_session_id_on_success(
    client_with_mocked_db: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 정상 케이스에서는 Repository가 실제로 호출되므로 패치 필요
    saved_session = Session(
        id="abc-123",
        question="질문",
        selected_role_ids=["proposer", "synthesizer"],
        status=SessionStatus.PENDING,
        current_stage=None,
        synthesis=None,
        error_message=None,
        created_at=datetime.now(timezone.utc),
        expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
    )

    async def fake_save(self: object, session: Session) -> Session:
        return saved_session

    monkeypatch.setattr(
        "app.domains.brainstorm.adapter.outbound.persistence."
        "session_repository.SessionRepository.save",
        fake_save,
    )

    # 백그라운드 파이프라인은 노옵으로 — 실제 LLM/DB 호출 안 함
    async def noop(session_id: str, settings: object) -> None:
        return None

    monkeypatch.setattr(
        "app.domains.brainstorm.adapter.inbound.api.brainstorm_router._run_pipeline_in_background",
        noop,
    )

    response = await client_with_mocked_db.post(
        "/api/v1/brainstorm/sessions",
        json={"question": "질문", "selected_role_ids": ["proposer"]},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["session_id"] == "abc-123"


# ---------- GET /sessions/{id}: 에러 케이스 ----------


async def test_get_session_returns_404_for_unknown_id(
    client_with_mocked_db: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_get(self: object, session_id: str) -> Session | None:
        return None

    monkeypatch.setattr(
        "app.domains.brainstorm.adapter.outbound.persistence."
        "session_repository.SessionRepository.get",
        fake_get,
    )

    response = await client_with_mocked_db.get("/api/v1/brainstorm/sessions/missing-id")
    assert response.status_code == 404
    assert response.json()["success"] is False


async def test_get_session_returns_410_for_expired(
    client_with_mocked_db: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expired = Session(
        id="expired-1",
        question="q",
        selected_role_ids=["proposer", "synthesizer"],
        status=SessionStatus.COMPLETED,
        current_stage=None,
        synthesis=None,
        error_message=None,
        created_at=datetime.now(timezone.utc) - timedelta(hours=48),
        expires_at=datetime.now(timezone.utc) - timedelta(hours=1),
    )

    async def fake_get(self: object, session_id: str) -> Session | None:
        return expired

    monkeypatch.setattr(
        "app.domains.brainstorm.adapter.outbound.persistence."
        "session_repository.SessionRepository.get",
        fake_get,
    )

    response = await client_with_mocked_db.get("/api/v1/brainstorm/sessions/expired-1")
    assert response.status_code == 410
    assert response.json()["success"] is False
