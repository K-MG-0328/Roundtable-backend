from datetime import datetime, timedelta, timezone

import pytest

from app.common.exception.app_exception import AppException
from app.domains.brainstorm.application.port.brainstorm_repository_port import (
    RoleResponseRepositoryPort,
    SessionRepositoryPort,
)
from app.domains.brainstorm.application.usecase.get_session_usecase import (
    GetSessionUseCase,
)
from app.domains.brainstorm.domain.entity.role_response import RoleResponse
from app.domains.brainstorm.domain.entity.session import Session
from app.domains.brainstorm.domain.value_object.stage import SessionStatus, Stage


class InMemorySessionRepo(SessionRepositoryPort):
    def __init__(self, sessions: list[Session]) -> None:
        self._sessions = {s.id: s for s in sessions if s.id}

    async def save(self, session: Session) -> Session:
        return session

    async def get(self, session_id: str) -> Session | None:
        return self._sessions.get(session_id)

    async def update(self, session: Session) -> Session:
        return session

    async def list_by_user(
        self, user_id: str, limit: int, cursor: str | None
    ) -> tuple[list[Session], str | None]:
        return [], None


class InMemoryResponseRepo(RoleResponseRepositoryPort):
    def __init__(self, responses: list[RoleResponse]) -> None:
        self._responses = responses

    async def save(self, response: RoleResponse) -> RoleResponse:
        return response

    async def list_by_session(self, session_id: str) -> list[RoleResponse]:
        return [r for r in self._responses if r.session_id == session_id]

    async def list_by_session_and_stage(self, session_id: str, stage: Stage) -> list[RoleResponse]:
        return [r for r in self._responses if r.session_id == session_id and r.stage == stage]


def _session(
    id: str = "s1",
    expires_in_hours: float = 24.0,
) -> Session:
    now = datetime.now(timezone.utc)
    return Session(
        id=id,
        question="q",
        selected_role_ids=["proposer", "synthesizer"],
        status=SessionStatus.COMPLETED,
        current_stage=None,
        synthesis=None,
        error_message=None,
        created_at=now,
        expires_at=now + timedelta(hours=expires_in_hours),
    )


@pytest.mark.asyncio
async def test_get_session_returns_session_with_responses() -> None:
    s = _session()
    response = RoleResponse(
        id="r1",
        session_id="s1",
        role_id="proposer",
        model="fake",
        stage=Stage.GENERATION,
        content={"core_claim": "x"},
        is_failed=False,
        error_message=None,
        created_at=datetime.now(timezone.utc),
    )
    usecase = GetSessionUseCase(InMemorySessionRepo([s]), InMemoryResponseRepo([response]))

    got_session, got_responses = await usecase.execute("s1")

    assert got_session.id == "s1"
    assert len(got_responses) == 1
    assert got_responses[0].role_id == "proposer"


@pytest.mark.asyncio
async def test_get_session_raises_404_when_not_found() -> None:
    usecase = GetSessionUseCase(InMemorySessionRepo([]), InMemoryResponseRepo([]))

    with pytest.raises(AppException) as exc:
        await usecase.execute("missing")
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_get_session_raises_410_when_expired() -> None:
    expired = _session(id="expired", expires_in_hours=-1)  # 1시간 전 만료
    usecase = GetSessionUseCase(InMemorySessionRepo([expired]), InMemoryResponseRepo([]))

    with pytest.raises(AppException) as exc:
        await usecase.execute("expired")
    assert exc.value.status_code == 410
