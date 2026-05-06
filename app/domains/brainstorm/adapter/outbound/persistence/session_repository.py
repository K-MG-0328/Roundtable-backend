from datetime import datetime
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exception.app_exception import AppException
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

CURSOR_SEP = "|"


def _encode_cursor(created_at: datetime, session_id: UUID) -> str:
    return f"{created_at.isoformat()}{CURSOR_SEP}{session_id}"


def _decode_cursor(raw: str) -> tuple[datetime, UUID]:
    try:
        ts_str, id_str = raw.split(CURSOR_SEP, 1)
        return datetime.fromisoformat(ts_str), UUID(id_str)
    except (ValueError, AttributeError) as exc:
        raise AppException(400, "Invalid cursor") from exc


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

    async def list_by_user(
        self, user_id: str, limit: int, cursor: str | None
    ) -> tuple[list[Session], str | None]:
        stmt = select(SessionORM).where(SessionORM.user_id == UUID(user_id))
        if cursor:
            cursor_ts, cursor_id = _decode_cursor(cursor)
            stmt = stmt.where(
                or_(
                    SessionORM.created_at < cursor_ts,
                    and_(
                        SessionORM.created_at == cursor_ts,
                        SessionORM.id < cursor_id,
                    ),
                )
            )
        stmt = stmt.order_by(SessionORM.created_at.desc(), SessionORM.id.desc()).limit(limit + 1)
        result = await self._session.execute(stmt)
        rows = list(result.scalars().all())
        has_more = len(rows) > limit
        items = [to_entity(o) for o in rows[:limit]]
        next_cursor = None
        if has_more and items:
            last_orm = rows[limit - 1]
            next_cursor = _encode_cursor(last_orm.created_at, last_orm.id)
        return items, next_cursor
