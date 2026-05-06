from datetime import datetime, timezone

import pytest

from app.common.exception.app_exception import AppException
from app.domains.brainstorm.application.port.brainstorm_repository_port import (
    SessionRepositoryPort,
)
from app.domains.brainstorm.application.usecase.start_session_usecase import (
    StartSessionUseCase,
)
from app.domains.brainstorm.domain.entity.session import Session
from app.domains.brainstorm.domain.value_object.stage import SessionStatus


class InMemorySessionRepo(SessionRepositoryPort):
    def __init__(self) -> None:
        self.saved: list[Session] = []

    async def save(self, session: Session) -> Session:
        new_id = f"session-{len(self.saved) + 1}"
        new_session = Session(
            id=new_id,
            question=session.question,
            selected_role_ids=session.selected_role_ids,
            status=session.status,
            current_stage=session.current_stage,
            synthesis=session.synthesis,
            error_message=session.error_message,
            created_at=session.created_at,
            expires_at=session.expires_at,
            user_id=session.user_id,
        )
        self.saved.append(new_session)
        return new_session

    async def get(self, session_id: str) -> Session | None:
        return next((s for s in self.saved if s.id == session_id), None)

    async def update(self, session: Session) -> Session:
        return session

    async def list_by_user(
        self, user_id: str, limit: int, cursor: str | None
    ) -> tuple[list[Session], str | None]:
        items = [s for s in self.saved if s.user_id == user_id]
        return items[:limit], None


@pytest.mark.asyncio
async def test_start_session_creates_pending_session_with_synthesizer_auto_added() -> None:
    repo = InMemorySessionRepo()
    usecase = StartSessionUseCase(repo, ttl_hours=24)

    session = await usecase.execute(
        question="이 결제 플로우의 리스크는?",
        selected_role_ids=["proposer", "user_advocate"],
    )

    assert session.id is not None
    assert session.question == "이 결제 플로우의 리스크는?"
    assert session.status == SessionStatus.PENDING
    assert session.current_stage is None
    # 종합자가 자동 추가됨
    assert "synthesizer" in session.selected_role_ids
    assert set(session.selected_role_ids) == {"proposer", "user_advocate", "synthesizer"}


@pytest.mark.asyncio
async def test_start_session_does_not_duplicate_synthesizer_when_explicitly_selected() -> None:
    repo = InMemorySessionRepo()
    usecase = StartSessionUseCase(repo, ttl_hours=24)

    session = await usecase.execute(
        question="질문",
        selected_role_ids=["proposer", "synthesizer"],
    )

    assert session.selected_role_ids.count("synthesizer") == 1


@pytest.mark.asyncio
async def test_start_session_strips_whitespace_from_question() -> None:
    repo = InMemorySessionRepo()
    usecase = StartSessionUseCase(repo, ttl_hours=24)

    session = await usecase.execute(
        question="  앞뒤 공백 있는 질문  \n",
        selected_role_ids=["proposer"],
    )

    assert session.question == "앞뒤 공백 있는 질문"


@pytest.mark.asyncio
async def test_start_session_rejects_empty_question() -> None:
    repo = InMemorySessionRepo()
    usecase = StartSessionUseCase(repo, ttl_hours=24)

    with pytest.raises(AppException) as exc:
        await usecase.execute(question="   ", selected_role_ids=["proposer"])
    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_start_session_rejects_unknown_role_id() -> None:
    repo = InMemorySessionRepo()
    usecase = StartSessionUseCase(repo, ttl_hours=24)

    with pytest.raises(AppException) as exc:
        await usecase.execute(question="질문", selected_role_ids=["nonexistent"])
    assert exc.value.status_code == 400
    assert "nonexistent" in exc.value.message


@pytest.mark.asyncio
async def test_start_session_rejects_synthesizer_only_selection() -> None:
    """종합자 외에 참여 역할이 1개 이상 있어야 한다."""
    repo = InMemorySessionRepo()
    usecase = StartSessionUseCase(repo, ttl_hours=24)

    with pytest.raises(AppException) as exc:
        await usecase.execute(question="질문", selected_role_ids=["synthesizer"])
    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_start_session_sets_expires_at_from_ttl() -> None:
    repo = InMemorySessionRepo()
    usecase = StartSessionUseCase(repo, ttl_hours=12)

    before = datetime.now(timezone.utc)
    session = await usecase.execute(question="질문", selected_role_ids=["proposer"])
    after = datetime.now(timezone.utc)

    delta_hours = (session.expires_at - session.created_at).total_seconds() / 3600
    assert 11.99 < delta_hours < 12.01
    assert before <= session.created_at <= after


@pytest.mark.asyncio
async def test_start_session_attaches_user_id_when_provided() -> None:
    repo = InMemorySessionRepo()
    usecase = StartSessionUseCase(repo, ttl_hours=24)

    session = await usecase.execute(
        question="user-aware",
        selected_role_ids=["proposer"],
        user_id="user-42",
    )
    assert session.user_id == "user-42"


@pytest.mark.asyncio
async def test_start_session_defaults_user_id_to_none_for_anonymous() -> None:
    repo = InMemorySessionRepo()
    usecase = StartSessionUseCase(repo, ttl_hours=24)

    session = await usecase.execute(
        question="anonymous",
        selected_role_ids=["proposer"],
    )
    assert session.user_id is None
