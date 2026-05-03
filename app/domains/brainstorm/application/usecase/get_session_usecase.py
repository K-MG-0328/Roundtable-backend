from datetime import datetime, timezone

from app.common.exception.app_exception import AppException
from app.domains.brainstorm.application.port.brainstorm_repository_port import (
    RoleResponseRepositoryPort,
    SessionRepositoryPort,
)
from app.domains.brainstorm.domain.entity.role_response import RoleResponse
from app.domains.brainstorm.domain.entity.session import Session


class GetSessionUseCase:
    def __init__(
        self,
        session_repo: SessionRepositoryPort,
        response_repo: RoleResponseRepositoryPort,
    ) -> None:
        self._session_repo = session_repo
        self._response_repo = response_repo

    async def execute(self, session_id: str) -> tuple[Session, list[RoleResponse]]:
        session = await self._session_repo.get(session_id)
        if session is None:
            raise AppException(404, "Session not found")
        if session.expires_at < datetime.now(timezone.utc):
            raise AppException(410, "Session expired")

        responses = await self._response_repo.list_by_session(session_id)
        return session, responses
