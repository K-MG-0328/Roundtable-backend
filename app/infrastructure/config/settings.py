from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # 환경
    env: str = "local"
    debug: bool = False

    # 서비스 포트 (uvicorn 바인딩)
    port: int = 8004

    # PostgreSQL
    postgres_user: str
    postgres_password: str
    postgres_host: str
    postgres_port: int = 5432
    postgres_db: str

    # Redis
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_password: Optional[str] = None

    # 인증 (JWT)
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    session_ttl_seconds: int = 86400

    # CORS
    cors_allowed_frontend_url: str = "http://localhost:3004"

    # Logging
    log_level: str = "INFO"

    # LLM Providers
    anthropic_api_key: Optional[str] = None
    openai_api_key: Optional[str] = None
    google_api_key: Optional[str] = None
    # 모델 ID는 .env로 오버라이드 가능. 기본값은 dev tier(저비용).
    # prod tier 후보는 .env.example 주석 참고.
    anthropic_model: str = "claude-haiku-4-5"
    openai_model: str = "gpt-4o-mini"
    google_model: str = "gemini-2.5-flash"

    # Brainstorm
    brainstorm_session_ttl_hours: int = 24

    # Kakao OAuth
    kakao_rest_api_key: str = ""
    kakao_client_secret: Optional[str] = None
    kakao_redirect_uri: str = "http://localhost:8004/api/v1/auth/kakao/callback"

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
