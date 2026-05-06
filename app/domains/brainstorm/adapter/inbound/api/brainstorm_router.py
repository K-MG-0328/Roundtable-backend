from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.auth.dependencies import get_current_user, get_optional_user
from app.common.response.base_response import BaseResponse
from app.domains.brainstorm.adapter.inbound.api.dto import (
    PersonaDTO,
    ProviderHealthDTO,
    ProvidersHealthDTO,
    RoleResponseDTO,
    SessionDTO,
    SessionListResponse,
    SessionSummaryDTO,
    StartSessionRequest,
    StartSessionResponse,
    SynthesisDTO,
)
from app.domains.brainstorm.adapter.outbound.llm.llm_factory import LlmFactory
from app.domains.brainstorm.adapter.outbound.persistence.role_response_repository import (
    RoleResponseRepository,
)
from app.domains.brainstorm.adapter.outbound.persistence.session_repository import (
    SessionRepository,
)
from app.domains.brainstorm.application.usecase.get_session_usecase import GetSessionUseCase
from app.domains.brainstorm.application.usecase.list_personas_usecase import (
    ListPersonasUseCase,
)
from app.domains.brainstorm.application.usecase.list_user_sessions_usecase import (
    ListUserSessionsUseCase,
)
from app.domains.brainstorm.application.usecase.run_pipeline_usecase import (
    RunPipelineUseCase,
)
from app.domains.brainstorm.application.usecase.start_session_usecase import (
    StartSessionUseCase,
)
from app.domains.brainstorm.domain.entity.role_response import RoleResponse
from app.domains.brainstorm.domain.entity.session import Session
from app.domains.user.domain.entity.user import User
from app.infrastructure.config.settings import Settings, get_settings
from app.infrastructure.database.database import AsyncSessionLocal, get_db

router = APIRouter(prefix="/brainstorm", tags=["brainstorm"])

DbSession = Annotated[AsyncSession, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]


@router.get("/health/providers", response_model=BaseResponse[ProvidersHealthDTO])
async def check_providers_health(
    settings: AppSettings,
) -> BaseResponse[ProvidersHealthDTO]:
    """각 LLM 프로바이더의 API 키 설정 여부와 사용 모델만 반환.

    실제 API 호출은 하지 않으므로 키가 없어도 200을 반환한다 (configured=false).
    .env 채우고 재시작했는지 빠르게 검증할 때 사용.
    """
    items = [
        ProviderHealthDTO(
            provider="ANTHROPIC",
            configured=bool(settings.anthropic_api_key),
            model=settings.anthropic_model,
        ),
        ProviderHealthDTO(
            provider="OPENAI",
            configured=bool(settings.openai_api_key),
            model=settings.openai_model,
        ),
        ProviderHealthDTO(
            provider="GOOGLE",
            configured=bool(settings.google_api_key),
            model=settings.google_model,
        ),
    ]
    return BaseResponse.ok(
        data=ProvidersHealthDTO(
            all_configured=all(p.configured for p in items),
            providers=items,
        )
    )


@router.get("/personas", response_model=BaseResponse[list[PersonaDTO]])
async def list_personas() -> BaseResponse[list[PersonaDTO]]:
    usecase = ListPersonasUseCase()
    roles = await usecase.execute()
    data = [
        PersonaDTO(
            id=r.id,
            name=r.name,
            description=r.description,
            suitable_for=r.suitable_for,
            provider=r.provider.value,
            is_default_selected=r.is_default_selected,
            is_synthesizer=r.is_synthesizer,
        )
        for r in roles
    ]
    return BaseResponse.ok(data=data)


@router.post("/sessions", response_model=BaseResponse[StartSessionResponse])
async def create_session(
    request: StartSessionRequest,
    background_tasks: BackgroundTasks,
    db: DbSession,
    settings: AppSettings,
    current_user: Annotated[User | None, Depends(get_optional_user)] = None,
) -> BaseResponse[StartSessionResponse]:
    repo = SessionRepository(db)
    usecase = StartSessionUseCase(repo, ttl_hours=settings.brainstorm_session_ttl_hours)
    session = await usecase.execute(
        question=request.question,
        selected_role_ids=request.selected_role_ids,
        user_id=current_user.id if current_user else None,
    )
    assert session.id is not None

    background_tasks.add_task(_run_pipeline_in_background, session.id, settings)
    return BaseResponse.ok(data=StartSessionResponse(session_id=session.id))


@router.get("/sessions", response_model=BaseResponse[SessionListResponse])
async def list_my_sessions(
    db: DbSession,
    current_user: Annotated[User, Depends(get_current_user)],
    limit: int = 20,
    cursor: str | None = None,
) -> BaseResponse[SessionListResponse]:
    assert current_user.id is not None
    repo = SessionRepository(db)
    usecase = ListUserSessionsUseCase(repo)
    items, next_cursor = await usecase.execute(
        user_id=current_user.id, limit=limit, cursor=cursor
    )
    summaries = [
        SessionSummaryDTO(
            id=s.id or "",
            question=s.question,
            status=s.status.value,
            created_at=s.created_at,
            synthesis_present=s.synthesis is not None,
        )
        for s in items
    ]
    return BaseResponse.ok(
        data=SessionListResponse(items=summaries, next_cursor=next_cursor),
    )


@router.get("/sessions/{session_id}", response_model=BaseResponse[SessionDTO])
async def get_session(
    session_id: str,
    db: DbSession,
) -> BaseResponse[SessionDTO]:
    session_repo = SessionRepository(db)
    response_repo = RoleResponseRepository(db)
    usecase = GetSessionUseCase(session_repo, response_repo)
    session, responses = await usecase.execute(session_id)

    return BaseResponse.ok(data=_to_session_dto(session, responses))


def _to_session_dto(session: Session, responses: list[RoleResponse]) -> SessionDTO:
    assert session.id is not None
    synthesis_dto = SynthesisDTO(**asdict(session.synthesis)) if session.synthesis else None
    return SessionDTO(
        id=session.id,
        question=session.question,
        selected_role_ids=session.selected_role_ids,
        status=session.status.value,
        current_stage=session.current_stage.value if session.current_stage else None,
        synthesis=synthesis_dto,
        error_message=session.error_message,
        created_at=session.created_at,
        expires_at=session.expires_at,
        responses=[
            RoleResponseDTO(
                role_id=r.role_id,
                model=r.model,
                stage=r.stage.value,
                content=r.content,
                is_failed=r.is_failed,
                error_message=r.error_message,
                created_at=r.created_at,
            )
            for r in responses
        ],
    )


async def _run_pipeline_in_background(session_id: str, settings: Settings) -> None:
    """BackgroundTasks에서 새 DB 세션을 열어 파이프라인 실행."""
    factory = LlmFactory(settings)
    async with AsyncSessionLocal() as db:
        session_repo = SessionRepository(db)
        response_repo = RoleResponseRepository(db)
        usecase = RunPipelineUseCase(session_repo, response_repo, factory.get)
        await usecase.execute(session_id)
