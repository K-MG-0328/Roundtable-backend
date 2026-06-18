from uuid import UUID

from app.domains.user.domain.entity.user import User
from app.domains.user.infrastructure.orm.user_orm import UserORM


def to_entity(orm: UserORM) -> User:
    return User(
        id=str(orm.id),
        provider=orm.provider,
        provider_user_id=orm.provider_user_id,
        email=orm.email,
        nickname=orm.nickname,
        created_at=orm.created_at,
    )


def to_orm(entity: User) -> UserORM:
    orm = UserORM(
        provider=entity.provider,
        provider_user_id=entity.provider_user_id,
        email=entity.email,
        nickname=entity.nickname,
        created_at=entity.created_at,
    )
    if entity.id is not None:
        orm.id = UUID(entity.id)
    return orm
