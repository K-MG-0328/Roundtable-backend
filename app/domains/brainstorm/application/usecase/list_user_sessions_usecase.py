from app.domains.brainstorm.application.port.brainstorm_repository_port import (
    SessionRepositoryPort,
)
from app.domains.brainstorm.domain.entity.session import Session

DEFAULT_LIMIT = 20
MAX_LIMIT = 100


class ListUserSessionsUseCase:
    def __init__(self, session_repo: SessionRepositoryPort) -> None:
        self._session_repo = session_repo

    async def execute(
        self, user_id: str, limit: int = DEFAULT_LIMIT, cursor: str | None = None
    ) -> tuple[list[Session], str | None]:
        bounded_limit = max(1, min(limit, MAX_LIMIT))
        return await self._session_repo.list_by_user(user_id, bounded_limit, cursor)
