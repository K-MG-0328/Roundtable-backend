from typing import Any
from urllib.parse import urlencode

import httpx

from app.common.exception.app_exception import AppException
from app.domains.user.application.port.kakao_oauth_port import KakaoOAuthPort, KakaoProfile

KAKAO_AUTHORIZE_URL = "https://kauth.kakao.com/oauth/authorize"
KAKAO_TOKEN_URL = "https://kauth.kakao.com/oauth/token"
KAKAO_USER_ME_URL = "https://kapi.kakao.com/v2/user/me"
DEFAULT_TIMEOUT_SECONDS = 10.0


class KakaoOAuthClient(KakaoOAuthPort):
    def __init__(
        self,
        rest_api_key: str,
        redirect_uri: str,
        client_secret: str | None = None,
    ) -> None:
        self._rest_api_key = rest_api_key
        self._redirect_uri = redirect_uri
        self._client_secret = client_secret

    def authorize_url(self, state: str) -> str:
        params = {
            "response_type": "code",
            "client_id": self._rest_api_key,
            "redirect_uri": self._redirect_uri,
            "state": state,
        }
        return f"{KAKAO_AUTHORIZE_URL}?{urlencode(params)}"

    async def exchange_code_for_profile(self, code: str) -> KakaoProfile:
        if not self._rest_api_key:
            raise AppException(500, "Kakao OAuth not configured")

        async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT_SECONDS) as client:
            access_token = await self._fetch_access_token(client, code)
            return await self._fetch_profile(client, access_token)

    async def _fetch_access_token(self, client: httpx.AsyncClient, code: str) -> str:
        body: dict[str, str] = {
            "grant_type": "authorization_code",
            "client_id": self._rest_api_key,
            "redirect_uri": self._redirect_uri,
            "code": code,
        }
        if self._client_secret:
            body["client_secret"] = self._client_secret

        response = await client.post(
            KAKAO_TOKEN_URL,
            data=body,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        if response.status_code != 200:
            raise AppException(401, "Kakao token exchange failed")
        payload: Any = response.json()
        token = payload.get("access_token") if isinstance(payload, dict) else None
        if not isinstance(token, str) or not token:
            raise AppException(401, "Kakao token response missing access_token")
        return token

    async def _fetch_profile(
        self, client: httpx.AsyncClient, access_token: str
    ) -> KakaoProfile:
        response = await client.get(
            KAKAO_USER_ME_URL,
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if response.status_code != 200:
            raise AppException(401, "Kakao user info fetch failed")
        payload: Any = response.json()
        if not isinstance(payload, dict):
            raise AppException(401, "Kakao user info malformed")

        kakao_id = payload.get("id")
        if kakao_id is None:
            raise AppException(401, "Kakao user info missing id")

        kakao_account = payload.get("kakao_account") or {}
        email = kakao_account.get("email") if isinstance(kakao_account, dict) else None
        properties = payload.get("properties") or {}
        nickname = properties.get("nickname") if isinstance(properties, dict) else None
        if nickname is None and isinstance(kakao_account, dict):
            profile = kakao_account.get("profile") or {}
            if isinstance(profile, dict):
                nickname = profile.get("nickname")

        return KakaoProfile(
            provider_user_id=str(kakao_id),
            email=email if isinstance(email, str) else None,
            nickname=nickname if isinstance(nickname, str) else None,
        )
