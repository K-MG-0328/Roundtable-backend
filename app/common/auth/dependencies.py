from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.auth.bearer import bearer_scheme
from app.common.exception.app_exception import AppException
from app.domains.user.adapter.outbound.persistence.user_repository import UserRepository
from app.domains.user.adapter.outbound.security.jose_token_issuer import JoseTokenIssuer
from app.domains.user.domain.entity.user import User
from app.infrastructure.config.settings import Settings, get_settings
from app.infrastructure.database.database import get_db


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[AsyncSession, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppException(401, "Authentication required")

    issuer = JoseTokenIssuer(
        secret_key=settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    user_id = issuer.decode(credentials.credentials)

    repo = UserRepository(db)
    user = await repo.get(user_id)
    if user is None:
        raise AppException(401, "User no longer exists")
    return user


async def get_optional_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[AsyncSession, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> User | None:
    if credentials is None or credentials.scheme.lower() != "bearer":
        return None
    try:
        issuer = JoseTokenIssuer(
            secret_key=settings.jwt_secret_key,
            algorithm=settings.jwt_algorithm,
        )
        user_id = issuer.decode(credentials.credentials)
    except AppException:
        return None
    repo = UserRepository(db)
    return await repo.get(user_id)
