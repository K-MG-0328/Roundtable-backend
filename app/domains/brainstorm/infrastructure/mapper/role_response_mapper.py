from uuid import UUID

from app.domains.brainstorm.domain.entity.role_response import RoleResponse
from app.domains.brainstorm.domain.value_object.stage import Stage
from app.domains.brainstorm.infrastructure.orm.role_response_orm import RoleResponseORM


def to_entity(orm: RoleResponseORM) -> RoleResponse:
    return RoleResponse(
        id=str(orm.id),
        session_id=str(orm.session_id),
        role_id=orm.role_id,
        model=orm.model,
        stage=Stage(orm.stage),
        content=dict(orm.content),
        is_failed=orm.is_failed,
        error_message=orm.error_message,
        created_at=orm.created_at,
    )


def to_orm(entity: RoleResponse) -> RoleResponseORM:
    orm = RoleResponseORM(
        session_id=UUID(entity.session_id),
        role_id=entity.role_id,
        model=entity.model,
        stage=entity.stage.value,
        content=dict(entity.content),
        is_failed=entity.is_failed,
        error_message=entity.error_message,
        created_at=entity.created_at,
    )
    if entity.id is not None:
        orm.id = UUID(entity.id)
    return orm
