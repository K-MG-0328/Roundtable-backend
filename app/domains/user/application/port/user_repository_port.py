from abc import ABC, abstractmethod

from app.domains.user.domain.entity.user import User


class UserRepositoryPort(ABC):
    @abstractmethod
    async def save(self, user: User) -> User: ...

    @abstractmethod
    async def get(self, user_id: str) -> User | None: ...

    @abstractmethod
    async def get_by_provider_account(
        self, provider: str, provider_user_id: str
    ) -> User | None: ...
