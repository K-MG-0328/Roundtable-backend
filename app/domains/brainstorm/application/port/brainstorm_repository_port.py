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


class RoleResponseRepositoryPort(ABC):
    @abstractmethod
    async def save(self, response: RoleResponse) -> RoleResponse: ...

    @abstractmethod
    async def list_by_session(self, session_id: str) -> list[RoleResponse]: ...

    @abstractmethod
    async def list_by_session_and_stage(
        self, session_id: str, stage: Stage
    ) -> list[RoleResponse]: ...
