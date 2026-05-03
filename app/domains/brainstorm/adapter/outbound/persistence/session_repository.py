from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.brainstorm.application.port.brainstorm_repository_port import (
    SessionRepositoryPort,
)
from app.domains.brainstorm.domain.entity.session import Session
from app.domains.brainstorm.infrastructure.mapper.session_mapper import (
    apply_to_orm,
    to_entity,
    to_orm,
)
from app.domains.brainstorm.infrastructure.orm.session_orm import SessionORM


class SessionRepository(SessionRepositoryPort):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, session: Session) -> Session:
        orm = to_orm(session)
        self._session.add(orm)
        await self._session.commit()
        await self._session.refresh(orm)
        return to_entity(orm)

    async def get(self, session_id: str) -> Session | None:
        orm = await self._session.get(SessionORM, UUID(session_id))
        return to_entity(orm) if orm else None

    async def update(self, session: Session) -> Session:
        if session.id is None:
            raise ValueError("Session id is required for update")
        result = await self._session.execute(
            select(SessionORM).where(SessionORM.id == UUID(session.id))
        )
        orm = result.scalar_one()
        apply_to_orm(session, orm)
        await self._session.commit()
        await self._session.refresh(orm)
        return to_entity(orm)
