"""4-stage 브레인스토밍 파이프라인 오케스트레이터.

Stage 1 (GENERATION): 참여 역할이 병렬로 독립 답변 생성
Stage 2 (SELF_CRITIQUE): 각 역할이 자기 답변 자기비판 (병렬)
Stage 4 (REVISION): 자기비판을 받아 답변 보완 (병렬)
Stage 5 (SYNTHESIS): 종합자가 합의/쟁점/권고 단일 호출

각 단계 결과는 모두 DB에 저장되어 폴링 클라이언트가 진행 상황을 볼 수 있다.
"""

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any, cast

from app.domains.brainstorm.application.port.brainstorm_repository_port import (
    RoleResponseRepositoryPort,
    SessionRepositoryPort,
)
from app.domains.brainstorm.application.port.llm_client_port import LlmClientPort
from app.domains.brainstorm.domain.entity.role_response import RoleResponse
from app.domains.brainstorm.domain.entity.session import Session
from app.domains.brainstorm.domain.entity.synthesis import SynthesisResult
from app.domains.brainstorm.domain.persona.planning_personas import (
    participating_roles,
    synthesizer_role,
)
from app.domains.brainstorm.domain.prompt import (
    generation_prompt,
    revision_prompt,
    self_critique_prompt,
    synthesis_prompt,
)
from app.domains.brainstorm.domain.value_object.role import Role
from app.domains.brainstorm.domain.value_object.stage import (
    SessionStatus,
    Stage,
)

logger = logging.getLogger(__name__)


class RunPipelineUseCase:
    def __init__(
        self,
        session_repo: SessionRepositoryPort,
        response_repo: RoleResponseRepositoryPort,
        llm_for_provider: Any,
    ) -> None:
        """llm_for_provider: callable(ModelProvider) -> LlmClientPort.
        팩토리를 직접 받지 않고 콜러블로 받아 도메인 결합도를 낮춘다.
        """
        self._session_repo = session_repo
        self._response_repo = response_repo
        self._llm_for_provider = llm_for_provider

    async def execute(self, session_id: str) -> None:
        log_ctx = {"session_id": session_id}
        session = await self._session_repo.get(session_id)
        if session is None:
            logger.error("Session not found", extra=log_ctx)
            return

        logger.info("Pipeline started", extra=log_ctx)
        try:
            await self._run(session)
            logger.info("Pipeline completed", extra={**log_ctx, "status": session.status.value})
        except Exception as e:
            logger.exception("Pipeline failed", extra=log_ctx)
            session.status = SessionStatus.FAILED
            session.error_message = str(e)
            await self._session_repo.update(session)

    async def _run(self, session: Session) -> None:
        roles = participating_roles(session.selected_role_ids)
        if not roles:
            raise ValueError("No participating roles selected")

        session.status = SessionStatus.RUNNING
        session.current_stage = Stage.GENERATION
        await self._session_repo.update(session)

        # Stage 1: 독립 생성
        gen_results = await asyncio.gather(
            *(self._stage_generation(session, role) for role in roles),
            return_exceptions=False,
        )

        # Stage 2: 자기비판 (1단계 결과를 입력)
        session.current_stage = Stage.SELF_CRITIQUE
        await self._session_repo.update(session)

        critique_results = await asyncio.gather(
            *(
                self._stage_self_critique(session, role, gen)
                for role, gen in zip(roles, gen_results, strict=True)
            ),
            return_exceptions=False,
        )

        # Stage 4: 응답 및 수정
        session.current_stage = Stage.REVISION
        await self._session_repo.update(session)

        revision_results = await asyncio.gather(
            *(
                self._stage_revision(session, role, gen, crit)
                for role, gen, crit in zip(roles, gen_results, critique_results, strict=True)
            ),
            return_exceptions=False,
        )

        # Stage 5: 종합
        session.current_stage = Stage.SYNTHESIS
        await self._session_repo.update(session)

        synthesis = await self._stage_synthesis(session, roles, revision_results)
        session.synthesis = synthesis
        session.status = SessionStatus.COMPLETED
        session.current_stage = None
        await self._session_repo.update(session)

    async def _stage_generation(self, session: Session, role: Role) -> RoleResponse:
        client = self._llm_for_provider(role.provider)
        sys_prompt = generation_prompt.build_system_prompt(role)
        usr_prompt = generation_prompt.build_user_prompt(session.question)
        return await self._call_and_save(
            session, role, client, Stage.GENERATION, sys_prompt, usr_prompt
        )

    async def _stage_self_critique(
        self, session: Session, role: Role, gen: RoleResponse
    ) -> RoleResponse:
        client = self._llm_for_provider(role.provider)
        sys_prompt = self_critique_prompt.build_system_prompt(role)
        usr_prompt = self_critique_prompt.build_user_prompt(session.question, gen.content)
        return await self._call_and_save(
            session, role, client, Stage.SELF_CRITIQUE, sys_prompt, usr_prompt
        )

    async def _stage_revision(
        self,
        session: Session,
        role: Role,
        gen: RoleResponse,
        crit: RoleResponse,
    ) -> RoleResponse:
        client = self._llm_for_provider(role.provider)
        sys_prompt = revision_prompt.build_system_prompt(role)
        usr_prompt = revision_prompt.build_user_prompt(session.question, gen.content, crit.content)
        return await self._call_and_save(
            session, role, client, Stage.REVISION, sys_prompt, usr_prompt
        )

    async def _stage_synthesis(
        self,
        session: Session,
        roles: list[Role],
        revisions: list[RoleResponse],
    ) -> SynthesisResult:
        synth_role = synthesizer_role()
        client = self._llm_for_provider(synth_role.provider)
        sys_prompt = synthesis_prompt.build_system_prompt(synth_role)

        role_outputs: list[dict[str, object]] = [
            {
                "role": role.name,
                "model": rev.model,
                "revised": rev.content,
            }
            for role, rev in zip(roles, revisions, strict=True)
        ]
        usr_prompt = synthesis_prompt.build_user_prompt(session.question, role_outputs)

        try:
            text = await client.complete_json(sys_prompt, usr_prompt, max_output_tokens=4096)
            data = _safe_json(text)
            return SynthesisResult(
                consensus=_str_list(data.get("consensus")),
                majority_view=_str_list(data.get("majority_view")),
                open_disputes=_str_list(data.get("open_disputes")),
                recommendations=_str_list(data.get("recommendations")),
                summary=str(data.get("summary", "")),
            )
        except Exception as e:
            logger.exception(
                "Synthesis stage failed",
                extra={"session_id": session.id, "model": client.model_id},
            )
            return SynthesisResult(summary=f"종합 생성 실패: {e}")

    async def _call_and_save(
        self,
        session: Session,
        role: Role,
        client: LlmClientPort,
        stage: Stage,
        system_prompt: str,
        user_prompt: str,
    ) -> RoleResponse:
        is_failed = False
        error_message: str | None = None
        content: dict[str, object] = {}
        try:
            text = await client.complete_json(system_prompt, user_prompt, max_output_tokens=4096)
            content = _safe_json(text)
        except Exception as e:
            logger.exception(
                "Role stage failed",
                extra={
                    "session_id": session.id,
                    "role_id": role.id,
                    "stage": stage.value,
                    "model": client.model_id,
                },
            )
            is_failed = True
            error_message = str(e)

        assert session.id is not None
        response = RoleResponse(
            id=None,
            session_id=session.id,
            role_id=role.id,
            model=client.model_id,
            stage=stage,
            content=content,
            is_failed=is_failed,
            error_message=error_message,
            created_at=datetime.now(timezone.utc),
        )
        return await self._response_repo.save(response)


def _str_list(value: object) -> list[str]:
    """LLM이 반환한 임의 값에서 문자열 리스트만 안전하게 추출."""
    if isinstance(value, list):
        return [str(item) for item in value]
    return []


def _safe_json(text: str) -> dict[str, object]:
    """JSON 파싱 실패 시 마크다운 코드 펜스를 벗기고 재시도."""
    text = text.strip()
    try:
        return cast(dict[str, object], json.loads(text))
    except json.JSONDecodeError:
        pass

    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        try:
            return cast(dict[str, object], json.loads("\n".join(lines)))
        except json.JSONDecodeError:
            pass

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return cast(dict[str, object], json.loads(text[start : end + 1]))
    return {"raw": text}
