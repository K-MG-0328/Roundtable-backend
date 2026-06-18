from datetime import datetime, timezone

from app.domains.user.application.port.kakao_oauth_port import KakaoOAuthPort
from app.domains.user.application.port.token_issuer_port import TokenIssuerPort
from app.domains.user.application.port.user_repository_port import UserRepositoryPort
from app.domains.user.domain.entity.user import User

KAKAO_PROVIDER = "kakao"


class KakaoLoginUseCase:
    """카카오 OAuth code → 사용자 upsert → 우리 JWT 발급."""

    def __init__(
        self,
        repo: UserRepositoryPort,
        oauth: KakaoOAuthPort,
        token_issuer: TokenIssuerPort,
    ) -> None:
        self._repo = repo
        self._oauth = oauth
        self._token_issuer = token_issuer

    async def execute(self, code: str) -> tuple[User, str]:
        profile = await self._oauth.exchange_code_for_profile(code)
        existing = await self._repo.get_by_provider_account(
            provider=KAKAO_PROVIDER,
            provider_user_id=profile.provider_user_id,
        )
        if existing is not None:
            user = existing
        else:
            user = await self._repo.save(
                User(
                    id=None,
                    provider=KAKAO_PROVIDER,
                    provider_user_id=profile.provider_user_id,
                    email=profile.email,
                    nickname=profile.nickname,
                    created_at=datetime.now(timezone.utc),
                )
            )
        assert user.id is not None
        token = self._token_issuer.issue(user.id)
        return user, token
