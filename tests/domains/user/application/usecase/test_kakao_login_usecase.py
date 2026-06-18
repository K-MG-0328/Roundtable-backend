from datetime import datetime, timezone

import pytest

from app.domains.user.application.port.kakao_oauth_port import KakaoOAuthPort, KakaoProfile
from app.domains.user.application.port.token_issuer_port import TokenIssuerPort
from app.domains.user.application.port.user_repository_port import UserRepositoryPort
from app.domains.user.application.usecase.kakao_login_usecase import (
    KAKAO_PROVIDER,
    KakaoLoginUseCase,
)
from app.domains.user.domain.entity.user import User


class InMemoryUserRepo(UserRepositoryPort):
    def __init__(self) -> None:
        self.users: list[User] = []
        self._counter = 0

    async def save(self, user: User) -> User:
        self._counter += 1
        new = User(
            id=f"user-{self._counter}",
            provider=user.provider,
            provider_user_id=user.provider_user_id,
            email=user.email,
            nickname=user.nickname,
            created_at=user.created_at,
        )
        self.users.append(new)
        return new

    async def get(self, user_id: str) -> User | None:
        return next((u for u in self.users if u.id == user_id), None)

    async def get_by_provider_account(
        self, provider: str, provider_user_id: str
    ) -> User | None:
        return next(
            (
                u
                for u in self.users
                if u.provider == provider and u.provider_user_id == provider_user_id
            ),
            None,
        )


class FakeKakaoOAuth(KakaoOAuthPort):
    def __init__(self, profile: KakaoProfile) -> None:
        self._profile = profile
        self.exchange_calls: list[str] = []

    def authorize_url(self, state: str) -> str:
        return f"https://kakao.example/auth?state={state}"

    async def exchange_code_for_profile(self, code: str) -> KakaoProfile:
        self.exchange_calls.append(code)
        return self._profile


class FakeTokenIssuer(TokenIssuerPort):
    def __init__(self) -> None:
        self.issued: list[str] = []

    def issue(self, user_id: str) -> str:
        token = f"token::{user_id}"
        self.issued.append(token)
        return token

    def decode(self, token: str) -> str:
        return token.removeprefix("token::")


def _profile(provider_user_id: str = "kakao-1", email: str | None = "a@kakao.com") -> KakaoProfile:
    return KakaoProfile(
        provider_user_id=provider_user_id,
        email=email,
        nickname="Alice",
    )


@pytest.mark.asyncio
async def test_first_kakao_login_creates_user_and_returns_token() -> None:
    repo = InMemoryUserRepo()
    oauth = FakeKakaoOAuth(_profile())
    usecase = KakaoLoginUseCase(repo=repo, oauth=oauth, token_issuer=FakeTokenIssuer())

    user, token = await usecase.execute(code="auth-code-1")

    assert user.id == "user-1"
    assert user.provider == KAKAO_PROVIDER
    assert user.provider_user_id == "kakao-1"
    assert token == "token::user-1"
    assert oauth.exchange_calls == ["auth-code-1"]
    assert len(repo.users) == 1


@pytest.mark.asyncio
async def test_returning_kakao_user_reuses_existing_record() -> None:
    """같은 카카오 ID로 다시 로그인하면 user는 추가되지 않고 동일 user_id로 토큰만 새로 발급."""
    repo = InMemoryUserRepo()
    # 사전에 한 번 등록된 사용자
    await repo.save(
        User(
            id=None,
            provider=KAKAO_PROVIDER,
            provider_user_id="kakao-1",
            email="old@kakao.com",
            nickname="OldName",
            created_at=datetime.now(timezone.utc),
        )
    )
    existing_id = repo.users[0].id

    oauth = FakeKakaoOAuth(_profile(email="new@kakao.com"))
    usecase = KakaoLoginUseCase(repo=repo, oauth=oauth, token_issuer=FakeTokenIssuer())

    user, token = await usecase.execute(code="code")

    assert user.id == existing_id
    assert token == f"token::{existing_id}"
    assert len(repo.users) == 1
    # 기존 데이터가 덮어써지지 않음 (현 정책: 첫 등록 시점 정보 유지)
    assert user.email == "old@kakao.com"
    assert user.nickname == "OldName"


@pytest.mark.asyncio
async def test_kakao_login_passes_email_none_when_user_didnt_consent() -> None:
    repo = InMemoryUserRepo()
    oauth = FakeKakaoOAuth(_profile(email=None))
    usecase = KakaoLoginUseCase(repo=repo, oauth=oauth, token_issuer=FakeTokenIssuer())

    user, _ = await usecase.execute(code="code")

    assert user.email is None
    assert user.nickname == "Alice"
