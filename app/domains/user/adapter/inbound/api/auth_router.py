import secrets
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Cookie, Depends, Query, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.auth.dependencies import get_current_user
from app.common.exception.app_exception import AppException
from app.common.response.base_response import BaseResponse
from app.domains.user.adapter.outbound.oauth.kakao_oauth_client import KakaoOAuthClient
from app.domains.user.adapter.outbound.persistence.user_repository import UserRepository
from app.domains.user.adapter.outbound.security.jose_token_issuer import JoseTokenIssuer
from app.domains.user.application.response.auth_responses import UserDTO
from app.domains.user.application.usecase.kakao_login_usecase import KakaoLoginUseCase
from app.domains.user.domain.entity.user import User
from app.infrastructure.config.settings import Settings, get_settings
from app.infrastructure.database.database import get_db

router = APIRouter(prefix="/auth", tags=["auth"])

DbSession = Annotated[AsyncSession, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]

KAKAO_STATE_COOKIE = "kakao_oauth_state"
KAKAO_STATE_TTL_SECONDS = 600


def _to_user_dto(user: User) -> UserDTO:
    assert user.id is not None
    return UserDTO(
        id=user.id,
        provider=user.provider,
        email=user.email,
        nickname=user.nickname,
        created_at=user.created_at,
    )


def _build_token_issuer(settings: Settings) -> JoseTokenIssuer:
    return JoseTokenIssuer(
        secret_key=settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )


def _build_kakao_client(settings: Settings) -> KakaoOAuthClient:
    return KakaoOAuthClient(
        rest_api_key=settings.kakao_rest_api_key,
        redirect_uri=settings.kakao_redirect_uri,
        client_secret=settings.kakao_client_secret,
    )


@router.get("/kakao/login")
async def kakao_login(settings: AppSettings) -> RedirectResponse:
    """카카오 인증 페이지로 302. CSRF state는 HttpOnly 쿠키에 저장."""
    if not settings.kakao_rest_api_key:
        raise AppException(500, "Kakao OAuth not configured")

    state = secrets.token_urlsafe(32)
    client = _build_kakao_client(settings)
    response = RedirectResponse(url=client.authorize_url(state), status_code=302)
    response.set_cookie(
        key=KAKAO_STATE_COOKIE,
        value=state,
        max_age=KAKAO_STATE_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=False,
        path="/",
    )
    return response


@router.get("/kakao/callback")
async def kakao_callback(
    db: DbSession,
    settings: AppSettings,
    code: Annotated[str | None, Query()] = None,
    state: Annotated[str | None, Query()] = None,
    error: Annotated[str | None, Query()] = None,
    saved_state: Annotated[str | None, Cookie(alias=KAKAO_STATE_COOKIE)] = None,
) -> RedirectResponse:
    """code 교환 → 우리 JWT 발급 → 프론트로 redirect.

    프론트에는 ?token=... 또는 ?error=... 쿼리로 결과 전달.
    """
    frontend_base = settings.cors_allowed_frontend_url.rstrip("/")
    callback_path = "/auth/callback"

    def _redirect_with(params: dict[str, str]) -> RedirectResponse:
        url = f"{frontend_base}{callback_path}?{urlencode(params)}"
        resp = RedirectResponse(url=url, status_code=302)
        resp.delete_cookie(KAKAO_STATE_COOKIE, path="/")
        return resp

    if error:
        return _redirect_with({"error": error})
    if not code:
        return _redirect_with({"error": "missing_code"})
    if not state or not saved_state or not secrets.compare_digest(state, saved_state):
        return _redirect_with({"error": "invalid_state"})

    try:
        usecase = KakaoLoginUseCase(
            repo=UserRepository(db),
            oauth=_build_kakao_client(settings),
            token_issuer=_build_token_issuer(settings),
        )
        _, token = await usecase.execute(code=code)
    except AppException as exc:
        return _redirect_with({"error": exc.message})

    return _redirect_with({"token": token})


@router.get("/me", response_model=BaseResponse[UserDTO])
async def me(
    current_user: Annotated[User, Depends(get_current_user)],
) -> BaseResponse[UserDTO]:
    return BaseResponse.ok(data=_to_user_dto(current_user))


@router.post("/logout", response_model=BaseResponse[None])
async def logout(response: Response) -> BaseResponse[None]:
    """클라이언트가 토큰을 폐기하는 엔드포인트(서버는 stateless)."""
    response.delete_cookie(KAKAO_STATE_COOKIE, path="/")
    return BaseResponse.ok(data=None, message="logged out")
