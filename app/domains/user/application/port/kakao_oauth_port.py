from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class KakaoProfile:
    provider_user_id: str  # 카카오 user id (string으로 통일)
    email: str | None
    nickname: str | None


class KakaoOAuthPort(ABC):
    @abstractmethod
    def authorize_url(self, state: str) -> str:
        """카카오 인증 페이지 URL을 반환."""
        ...

    @abstractmethod
    async def exchange_code_for_profile(self, code: str) -> KakaoProfile:
        """code → access_token 교환 → user info 조회 → 프로필 반환.

        실패 시 AppException(401, ...)을 던진다.
        """
        ...
