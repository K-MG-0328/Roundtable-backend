from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.brainstorm.application.port.brainstorm_repository_port import (
    RoleResponseRepositoryPort,
)
from app.domains.brainstorm.domain.entity.role_response import RoleResponse
from app.domains.brainstorm.domain.value_object.stage import Stage
from app.domains.brainstorm.infrastructure.mapper.role_response_mapper import (
    to_entity,
    to_orm,
)
from app.domains.brainstorm.infrastructure.orm.role_response_orm import RoleResponseORM


class RoleResponseRepository(RoleResponseRepositoryPort):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, response: RoleResponse) -> RoleResponse:
        orm = to_orm(response)
        self._session.add(orm)
        await self._session.commit()
        await self._session.refresh(orm)
        return to_entity(orm)

    async def list_by_session(self, session_id: str) -> list[RoleResponse]:
        result = await self._session.execute(
            select(RoleResponseORM)
            .where(RoleResponseORM.session_id == UUID(session_id))
            .order_by(RoleResponseORM.created_at)
        )
        return [to_entity(orm) for orm in result.scalars().all()]

    async def list_by_session_and_stage(self, session_id: str, stage: Stage) -> list[RoleResponse]:
        result = await self._session.execute(
            select(RoleResponseORM)
            .where(RoleResponseORM.session_id == UUID(session_id))
            .where(RoleResponseORM.stage == stage.value)
            .order_by(RoleResponseORM.created_at)
        )
        return [to_entity(orm) for orm in result.scalars().all()]
