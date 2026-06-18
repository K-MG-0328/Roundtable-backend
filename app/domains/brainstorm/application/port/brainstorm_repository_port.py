from abc import ABC, abstractmethod

from app.domains.brainstorm.domain.entity.role_response import RoleResponse
from app.domains.brainstorm.domain.entity.session import Session
from app.domains.brainstorm.domain.value_object.stage import Stage


class SessionRepositoryPort(ABC):
    @abstractmethod
    async def save(self, session: Session) -> Session: ...

    @abstractmethod
    async def get(self, session_id: str) -> Session | None: ...

    @abstractmethod
    async def update(self, session: Session) -> Session: ...

    @abstractmethod
    async def list_by_user(
        self, user_id: str, limit: int, cursor: str | None
    ) -> tuple[list[Session], str | None]:
        """user_id로 세션 목록을 created_at desc 정렬로 페이징 조회.

        cursor는 직전 결과의 마지막 (created_at_iso, id) 페어를 인코딩한 문자열.
        반환: (items, next_cursor) — next_cursor가 None이면 더 이상 없음.
        """
        ...


class RoleResponseRepositoryPort(ABC):
    @abstractmethod
    async def save(self, response: RoleResponse) -> RoleResponse: ...

    @abstractmethod
    async def list_by_session(self, session_id: str) -> list[RoleResponse]: ...

    @abstractmethod
    async def list_by_session_and_stage(
        self, session_id: str, stage: Stage
    ) -> list[RoleResponse]: ...
