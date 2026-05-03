"""LlmFactory 단위 테스트.

provider → adapter 매핑이 옳고, 키가 비어 있으면 명확한 AppException(500)을
던지며, 같은 provider 호출은 캐싱되는지 확인.
"""

from typing import Any

import pytest

from app.common.exception.app_exception import AppException
from app.domains.brainstorm.adapter.outbound.llm.anthropic_adapter import (
    AnthropicAdapter,
)
from app.domains.brainstorm.adapter.outbound.llm.gemini_adapter import GeminiAdapter
from app.domains.brainstorm.adapter.outbound.llm.llm_factory import LlmFactory
from app.domains.brainstorm.adapter.outbound.llm.openai_adapter import OpenAiAdapter
from app.domains.brainstorm.domain.value_object.stage import ModelProvider
from app.infrastructure.config.settings import Settings


def _settings(**overrides: Any) -> Settings:
    base: dict[str, Any] = {
        "postgres_user": "u",
        "postgres_password": "p",
        "postgres_host": "h",
        "postgres_db": "d",
        "jwt_secret_key": "secret",
        "anthropic_api_key": "ak",
        "openai_api_key": "ok",
        "google_api_key": "gk",
    }
    base.update(overrides)
    return Settings(**base)


def test_factory_returns_anthropic_adapter(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.domains.brainstorm.adapter.outbound.llm.anthropic_adapter.AsyncAnthropic",
        lambda **_: object(),
    )
    factory = LlmFactory(_settings())
    adapter = factory.get(ModelProvider.ANTHROPIC)
    assert isinstance(adapter, AnthropicAdapter)


def test_factory_returns_openai_adapter(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.domains.brainstorm.adapter.outbound.llm.openai_adapter.AsyncOpenAI",
        lambda **_: object(),
    )
    factory = LlmFactory(_settings())
    adapter = factory.get(ModelProvider.OPENAI)
    assert isinstance(adapter, OpenAiAdapter)


def test_factory_returns_gemini_adapter(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.domains.brainstorm.adapter.outbound.llm.gemini_adapter.genai.Client",
        lambda **_: object(),
    )
    factory = LlmFactory(_settings())
    adapter = factory.get(ModelProvider.GOOGLE)
    assert isinstance(adapter, GeminiAdapter)


def test_factory_caches_per_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.domains.brainstorm.adapter.outbound.llm.anthropic_adapter.AsyncAnthropic",
        lambda **_: object(),
    )
    factory = LlmFactory(_settings())
    a1 = factory.get(ModelProvider.ANTHROPIC)
    a2 = factory.get(ModelProvider.ANTHROPIC)
    assert a1 is a2  # 캐시 hit


def test_factory_raises_500_when_anthropic_key_missing() -> None:
    factory = LlmFactory(_settings(anthropic_api_key=None))
    with pytest.raises(AppException) as exc:
        factory.get(ModelProvider.ANTHROPIC)
    assert exc.value.status_code == 500
    assert "ANTHROPIC_API_KEY" in exc.value.message


def test_factory_raises_500_when_openai_key_missing() -> None:
    factory = LlmFactory(_settings(openai_api_key=""))  # 빈 문자열도 누락 취급
    with pytest.raises(AppException) as exc:
        factory.get(ModelProvider.OPENAI)
    assert exc.value.status_code == 500
    assert "OPENAI_API_KEY" in exc.value.message


def test_factory_raises_500_when_google_key_missing() -> None:
    factory = LlmFactory(_settings(google_api_key=None))
    with pytest.raises(AppException) as exc:
        factory.get(ModelProvider.GOOGLE)
    assert exc.value.status_code == 500
    assert "GOOGLE_API_KEY" in exc.value.message
