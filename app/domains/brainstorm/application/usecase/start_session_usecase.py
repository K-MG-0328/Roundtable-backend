from datetime import datetime, timedelta, timezone

from app.common.exception.app_exception import AppException
from app.domains.brainstorm.application.port.brainstorm_repository_port import (
    SessionRepositoryPort,
)
from app.domains.brainstorm.domain.entity.session import Session
from app.domains.brainstorm.domain.persona.planning_personas import (
    get_role,
    synthesizer_role,
)
from app.domains.brainstorm.domain.value_object.stage import SessionStatus


class StartSessionUseCase:
    def __init__(self, session_repo: SessionRepositoryPort, ttl_hours: int) -> None:
        self._session_repo = session_repo
        self._ttl_hours = ttl_hours

    async def execute(
        self,
        question: str,
        selected_role_ids: list[str],
        user_id: str | None = None,
    ) -> Session:
        if not question.strip():
            raise AppException(400, "Question must not be empty")

        # 종합자는 항상 포함
        synth_id = synthesizer_role().id
        merged_ids = list(selected_role_ids)
        if synth_id not in merged_ids:
            merged_ids.append(synth_id)

        for role_id in merged_ids:
            if get_role(role_id) is None:
                raise AppException(400, f"Unknown role id: {role_id}")

        # 종합자 외에 1개 이상 참여 필요
        if not [rid for rid in merged_ids if rid != synth_id]:
            raise AppException(400, "At least one participating role is required")

        now = datetime.now(timezone.utc)
        session = Session(
            id=None,
            question=question.strip(),
            selected_role_ids=merged_ids,
            status=SessionStatus.PENDING,
            current_stage=None,
            synthesis=None,
            error_message=None,
            created_at=now,
            expires_at=now + timedelta(hours=self._ttl_hours),
            user_id=user_id,
        )
        return await self._session_repo.save(session)
