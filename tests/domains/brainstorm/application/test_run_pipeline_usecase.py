"""RunPipelineUseCase 통합 테스트.

LLM 호출과 저장소를 모두 in-memory로 대체해 4단계 오케스트레이션의
순서, 단계별 호출 횟수, 실패 격리, 종합 결과 매핑을 검증한다.
"""

import json
from datetime import datetime, timedelta, timezone

import pytest

from app.domains.brainstorm.application.port.brainstorm_repository_port import (
    RoleResponseRepositoryPort,
    SessionRepositoryPort,
)
from app.domains.brainstorm.application.port.llm_client_port import LlmClientPort
from app.domains.brainstorm.application.usecase.run_pipeline_usecase import (
    RunPipelineUseCase,
)
from app.domains.brainstorm.domain.entity.role_response import RoleResponse
from app.domains.brainstorm.domain.entity.session import Session
from app.domains.brainstorm.domain.value_object.stage import (
    ModelProvider,
    SessionStatus,
    Stage,
)


def _detect_stage(system_prompt: str) -> Stage:
    """프롬프트에 들어가는 출력 스키마 키로 어느 단계 호출인지 식별.

    revision은 generation의 'core_claim' 마커를 'revised_core_claim'으로 포함하므로
    더 긴 마커부터 검사해야 한다.
    """
    if '"consensus"' in system_prompt:
        return Stage.SYNTHESIS
    if '"revised_core_claim"' in system_prompt:
        return Stage.REVISION
    if '"weakest_argument"' in system_prompt:
        return Stage.SELF_CRITIQUE
    return Stage.GENERATION


class FakeLlmClient(LlmClientPort):
    def __init__(self, model: str, scripted: dict[Stage, str] | None = None) -> None:
        self._model = model
        self._scripted = scripted or {}
        self.calls: list[tuple[Stage, str]] = []
        self.fail_stages: set[Stage] = set()

    @property
    def model_id(self) -> str:
        return self._model

    async def complete_json(
        self,
        system_prompt: str,
        user_prompt: str,
        max_output_tokens: int = 2048,
    ) -> str:
        stage = _detect_stage(system_prompt)
        self.calls.append((stage, system_prompt))
        if stage in self.fail_stages:
            raise RuntimeError(f"forced failure at stage {stage.value}")
        return self._scripted.get(stage, "{}")


class InMemorySessionRepo(SessionRepositoryPort):
    def __init__(self, session: Session) -> None:
        assert session.id is not None
        self._sessions: dict[str, Session] = {session.id: session}
        self.update_calls: list[tuple[SessionStatus, Stage | None]] = []

    async def save(self, session: Session) -> Session:
        assert session.id is not None
        self._sessions[session.id] = session
        return session

    async def get(self, session_id: str) -> Session | None:
        return self._sessions.get(session_id)

    async def update(self, session: Session) -> Session:
        assert session.id is not None
        self._sessions[session.id] = session
        self.update_calls.append((session.status, session.current_stage))
        return session

    async def list_by_user(
        self, user_id: str, limit: int, cursor: str | None
    ) -> tuple[list[Session], str | None]:
        return [], None


class InMemoryResponseRepo(RoleResponseRepositoryPort):
    def __init__(self) -> None:
        self.saved: list[RoleResponse] = []

    async def save(self, response: RoleResponse) -> RoleResponse:
        self.saved.append(response)
        return response

    async def list_by_session(self, session_id: str) -> list[RoleResponse]:
        return [r for r in self.saved if r.session_id == session_id]

    async def list_by_session_and_stage(self, session_id: str, stage: Stage) -> list[RoleResponse]:
        return [r for r in self.saved if r.session_id == session_id and r.stage == stage]


def _make_session() -> Session:
    now = datetime.now(timezone.utc)
    return Session(
        id="session-1",
        question="이 SaaS의 시장성은?",
        selected_role_ids=[
            "proposer",
            "user_advocate",
            "business_critic",
            "synthesizer",
        ],
        status=SessionStatus.PENDING,
        current_stage=None,
        synthesis=None,
        error_message=None,
        created_at=now,
        expires_at=now + timedelta(hours=24),
    )


@pytest.mark.asyncio
async def test_pipeline_runs_all_four_stages_and_completes() -> None:
    session = _make_session()
    session_repo = InMemorySessionRepo(session)
    response_repo = InMemoryResponseRepo()

    # 모든 stage에서 동일한 응답을 주는 LLM. system prompt에 stage 이름이 들어가면
    # 그 stage 응답을 돌려준다 (build_system_prompt가 페르소나/단계 텍스트 포함).
    synthesis_payload = json.dumps(
        {
            "summary": "두 의견 일치, 비즈니스 비판자만 다른 입장",
            "consensus": ["사용자 가치는 명확"],
            "majority_view": ["MVP 우선 출시"],
            "open_disputes": ["가격 모델"],
            "recommendations": ["베타 5명 인터뷰"],
        }
    )
    generic_payload = json.dumps({"core_claim": "x", "evidence": ["a"]})

    def make_client(provider: ModelProvider) -> LlmClientPort:
        return FakeLlmClient(
            model=f"fake-{provider.value.lower()}",
            scripted={
                Stage.GENERATION: generic_payload,
                Stage.SELF_CRITIQUE: generic_payload,
                Stage.REVISION: generic_payload,
                Stage.SYNTHESIS: synthesis_payload,
            },
        )

    usecase = RunPipelineUseCase(session_repo, response_repo, make_client)
    await usecase.execute("session-1")

    # 3개 참여 역할 × 3단계 (GEN/CRIT/REV) = 9개 RoleResponse 저장
    assert len(response_repo.saved) == 9
    stages_saved = {r.stage for r in response_repo.saved}
    assert stages_saved == {Stage.GENERATION, Stage.SELF_CRITIQUE, Stage.REVISION}

    # 단계별 3개씩
    for stage in [Stage.GENERATION, Stage.SELF_CRITIQUE, Stage.REVISION]:
        assert sum(1 for r in response_repo.saved if r.stage == stage) == 3

    # 세션 종료 상태
    final = await session_repo.get("session-1")
    assert final is not None
    assert final.status == SessionStatus.COMPLETED
    assert final.current_stage is None
    assert final.synthesis is not None
    assert final.synthesis.consensus == ["사용자 가치는 명확"]
    assert final.synthesis.open_disputes == ["가격 모델"]
    assert final.synthesis.summary.startswith("두 의견")


@pytest.mark.asyncio
async def test_pipeline_marks_failed_when_no_participating_roles() -> None:
    session = _make_session()
    session.selected_role_ids = ["synthesizer"]  # 종합자만 선택 → 참여 역할 0
    session_repo = InMemorySessionRepo(session)
    response_repo = InMemoryResponseRepo()

    def make_client(provider: ModelProvider) -> LlmClientPort:
        return FakeLlmClient(model="fake")

    usecase = RunPipelineUseCase(session_repo, response_repo, make_client)
    await usecase.execute("session-1")

    final = await session_repo.get("session-1")
    assert final is not None
    assert final.status == SessionStatus.FAILED
    assert final.error_message is not None


@pytest.mark.asyncio
async def test_pipeline_isolates_single_stage_failure() -> None:
    """한 역할의 한 단계가 실패해도 그 RoleResponse만 is_failed 마크되고
    파이프라인은 계속 진행되어 종합까지 도달한다.
    """
    session = _make_session()
    session_repo = InMemorySessionRepo(session)
    response_repo = InMemoryResponseRepo()

    synthesis_payload = json.dumps(
        {
            "summary": "부분 실패 있음",
            "consensus": [],
            "majority_view": [],
            "open_disputes": [],
            "recommendations": [],
        }
    )
    generic_payload = json.dumps({"core_claim": "x"})

    failing_client: FakeLlmClient | None = None

    def make_client(provider: ModelProvider) -> LlmClientPort:
        nonlocal failing_client
        scripted = {
            Stage.GENERATION: generic_payload,
            Stage.SELF_CRITIQUE: generic_payload,
            Stage.REVISION: generic_payload,
            Stage.SYNTHESIS: synthesis_payload,
        }
        # OPENAI provider만 GENERATION에서 실패하도록 설정
        if provider is ModelProvider.OPENAI:
            client = FakeLlmClient(model="fake-openai", scripted=scripted)
            client.fail_stages = {Stage.GENERATION}
            failing_client = client
            return client
        return FakeLlmClient(model=f"fake-{provider.value.lower()}", scripted=scripted)

    usecase = RunPipelineUseCase(session_repo, response_repo, make_client)
    await usecase.execute("session-1")

    final = await session_repo.get("session-1")
    assert final is not None
    # 한 역할의 한 단계 실패는 세션 전체 실패로 이어지지 않는다.
    assert final.status == SessionStatus.COMPLETED

    failed_responses = [r for r in response_repo.saved if r.is_failed]
    assert len(failed_responses) >= 1
    assert any(
        r.is_failed and r.stage == Stage.GENERATION and r.role_id == "user_advocate"
        for r in response_repo.saved
    )
