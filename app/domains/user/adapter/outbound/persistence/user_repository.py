from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.user.application.port.user_repository_port import UserRepositoryPort
from app.domains.user.domain.entity.user import User
from app.domains.user.infrastructure.mapper.user_mapper import to_entity, to_orm
from app.domains.user.infrastructure.orm.user_orm import UserORM


class UserRepository(UserRepositoryPort):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, user: User) -> User:
        orm = to_orm(user)
        self._session.add(orm)
        await self._session.commit()
        await self._session.refresh(orm)
        return to_entity(orm)

    async def get(self, user_id: str) -> User | None:
        try:
            uid = UUID(user_id)
        except ValueError:
            return None
        orm = await self._session.get(UserORM, uid)
        return to_entity(orm) if orm else None

    async def get_by_provider_account(
        self, provider: str, provider_user_id: str
    ) -> User | None:
        result = await self._session.execute(
            select(UserORM).where(
                UserORM.provider == provider,
                UserORM.provider_user_id == provider_user_id,
            )
        )
        orm = result.scalar_one_or_none()
        return to_entity(orm) if orm else None
