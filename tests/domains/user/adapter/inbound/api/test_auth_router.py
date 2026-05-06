"""Auth 라우터 통합 테스트 — 카카오 OAuth 흐름.

KakaoOAuthClient.exchange_code_for_profile를 monkeypatch로 가짜 응답 반환.
UserRepository는 in-memory store로 패치.
"""

from collections.abc import AsyncGenerator
from datetime import datetime, timezone
from unittest.mock import AsyncMock
from urllib.parse import parse_qs, urlparse

import pytest
from httpx import ASGITransport, AsyncClient

from app.domains.user.adapter.outbound.security.jose_token_issuer import JoseTokenIssuer
from app.domains.user.application.port.kakao_oauth_port import KakaoProfile
from app.domains.user.domain.entity.user import User
from app.infrastructure.config.settings import get_settings
from app.infrastructure.database.database import get_db


@pytest.fixture
async def client_with_mocked_db() -> AsyncGenerator[AsyncClient, None]:
    from main import app

    async def stub_db() -> AsyncGenerator[AsyncMock, None]:
        yield AsyncMock()

    app.dependency_overrides[get_db] = stub_db
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
            follow_redirects=False,
        ) as c:
            yield c
    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def in_memory_users(monkeypatch: pytest.MonkeyPatch) -> list[User]:
    store: list[User] = []
    counter = {"n": 0}

    async def fake_save(self: object, user: User) -> User:
        counter["n"] += 1
        new = User(
            id=f"user-{counter['n']}",
            provider=user.provider,
            provider_user_id=user.provider_user_id,
            email=user.email,
            nickname=user.nickname,
            created_at=user.created_at,
        )
        store.append(new)
        return new

    async def fake_get(self: object, user_id: str) -> User | None:
        return next((u for u in store if u.id == user_id), None)

    async def fake_get_by_provider_account(
        self: object, provider: str, provider_user_id: str
    ) -> User | None:
        return next(
            (
                u
                for u in store
                if u.provider == provider and u.provider_user_id == provider_user_id
            ),
            None,
        )

    target = "app.domains.user.adapter.outbound.persistence.user_repository.UserRepository"
    monkeypatch.setattr(f"{target}.save", fake_save)
    monkeypatch.setattr(f"{target}.get", fake_get)
    monkeypatch.setattr(f"{target}.get_by_provider_account", fake_get_by_provider_account)
    return store


@pytest.fixture
def configured_kakao(monkeypatch: pytest.MonkeyPatch) -> None:
    """Settings의 카카오 키를 테스트용 값으로 채운다."""
    get_settings.cache_clear()
    monkeypatch.setenv("KAKAO_REST_API_KEY", "test-kakao-rest-key")
    monkeypatch.setenv(
        "KAKAO_REDIRECT_URI", "http://localhost:8004/api/v1/auth/kakao/callback"
    )
    yield
    get_settings.cache_clear()


# ---------- /auth/kakao/login ----------


async def test_kakao_login_redirects_to_kakao_with_state_cookie(
    client_with_mocked_db: AsyncClient,
    configured_kakao: None,
) -> None:
    response = await client_with_mocked_db.get("/api/v1/auth/kakao/login")
    assert response.status_code == 302
    location = response.headers["location"]
    assert location.startswith("https://kauth.kakao.com/oauth/authorize?")
    qs = parse_qs(urlparse(location).query)
    assert qs["response_type"] == ["code"]
    assert qs["client_id"] == ["test-kakao-rest-key"]
    assert qs["redirect_uri"][0].endswith("/api/v1/auth/kakao/callback")
    assert qs["state"][0]
    set_cookie = response.headers.get("set-cookie", "")
    assert "kakao_oauth_state=" in set_cookie
    assert "HttpOnly" in set_cookie


async def test_kakao_login_500_when_not_configured(
    client_with_mocked_db: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    get_settings.cache_clear()
    monkeypatch.setenv("KAKAO_REST_API_KEY", "")
    response = await client_with_mocked_db.get("/api/v1/auth/kakao/login")
    assert response.status_code == 500
    get_settings.cache_clear()


# ---------- /auth/kakao/callback ----------


async def test_kakao_callback_redirects_to_frontend_with_token_on_success(
    client_with_mocked_db: AsyncClient,
    configured_kakao: None,
    in_memory_users: list[User],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_exchange(self: object, code: str) -> KakaoProfile:
        return KakaoProfile(
            provider_user_id="kakao-1234",
            email="alice@kakao.com",
            nickname="Alice",
        )

    monkeypatch.setattr(
        "app.domains.user.adapter.outbound.oauth.kakao_oauth_client."
        "KakaoOAuthClient.exchange_code_for_profile",
        fake_exchange,
    )

    # /login으로 state 쿠키 받기
    login_resp = await client_with_mocked_db.get("/api/v1/auth/kakao/login")
    state = parse_qs(urlparse(login_resp.headers["location"]).query)["state"][0]

    response = await client_with_mocked_db.get(
        "/api/v1/auth/kakao/callback",
        params={"code": "real-code", "state": state},
    )
    assert response.status_code == 302
    location = response.headers["location"]
    assert location.startswith("http://localhost:3004/auth/callback")
    qs = parse_qs(urlparse(location).query)
    assert "token" in qs
    assert qs["token"][0]
    # 같은 카카오 ID로 다시 콜백 → 동일 user_id 재사용 (upsert 의미)
    assert len(in_memory_users) == 1
    assert in_memory_users[0].provider == "kakao"
    assert in_memory_users[0].provider_user_id == "kakao-1234"


async def test_kakao_callback_invalid_state_redirects_with_error(
    client_with_mocked_db: AsyncClient,
    configured_kakao: None,
    in_memory_users: list[User],
) -> None:
    response = await client_with_mocked_db.get(
        "/api/v1/auth/kakao/callback",
        params={"code": "x", "state": "tampered"},
    )
    assert response.status_code == 302
    qs = parse_qs(urlparse(response.headers["location"]).query)
    assert qs.get("error") == ["invalid_state"]


async def test_kakao_callback_missing_code_redirects_with_error(
    client_with_mocked_db: AsyncClient,
    configured_kakao: None,
) -> None:
    response = await client_with_mocked_db.get("/api/v1/auth/kakao/callback")
    assert response.status_code == 302
    qs = parse_qs(urlparse(response.headers["location"]).query)
    assert "error" in qs


async def test_kakao_callback_kakao_error_param_propagates(
    client_with_mocked_db: AsyncClient,
    configured_kakao: None,
) -> None:
    response = await client_with_mocked_db.get(
        "/api/v1/auth/kakao/callback",
        params={"error": "access_denied"},
    )
    assert response.status_code == 302
    qs = parse_qs(urlparse(response.headers["location"]).query)
    assert qs["error"] == ["access_denied"]


async def test_kakao_callback_idempotent_for_returning_user(
    client_with_mocked_db: AsyncClient,
    configured_kakao: None,
    in_memory_users: list[User],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_exchange(self: object, code: str) -> KakaoProfile:
        return KakaoProfile(
            provider_user_id="kakao-9999",
            email=None,
            nickname="Bob",
        )

    monkeypatch.setattr(
        "app.domains.user.adapter.outbound.oauth.kakao_oauth_client."
        "KakaoOAuthClient.exchange_code_for_profile",
        fake_exchange,
    )

    # 두 번 callback → 한 user
    for _ in range(2):
        login = await client_with_mocked_db.get("/api/v1/auth/kakao/login")
        state = parse_qs(urlparse(login.headers["location"]).query)["state"][0]
        await client_with_mocked_db.get(
            "/api/v1/auth/kakao/callback",
            params={"code": "c", "state": state},
        )
    assert len(in_memory_users) == 1


# ---------- /auth/me ----------


async def test_me_returns_user_with_valid_token(
    client_with_mocked_db: AsyncClient,
    configured_kakao: None,
    in_memory_users: list[User],
) -> None:
    seeded = User(
        id="user-1",
        provider="kakao",
        provider_user_id="kakao-1",
        email="alice@kakao.com",
        nickname="Alice",
        created_at=datetime.now(timezone.utc),
    )
    in_memory_users.append(seeded)
    settings = get_settings()
    issuer = JoseTokenIssuer(
        secret_key=settings.jwt_secret_key, algorithm=settings.jwt_algorithm
    )
    token = issuer.issue("user-1")

    response = await client_with_mocked_db.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["id"] == "user-1"
    assert data["provider"] == "kakao"
    assert data["nickname"] == "Alice"


async def test_me_rejects_missing_token(client_with_mocked_db: AsyncClient) -> None:
    response = await client_with_mocked_db.get("/api/v1/auth/me")
    assert response.status_code == 401


async def test_me_rejects_invalid_token(client_with_mocked_db: AsyncClient) -> None:
    response = await client_with_mocked_db.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not-real"},
    )
    assert response.status_code == 401
