from app.common.exception.app_exception import AppException
from app.domains.brainstorm.adapter.outbound.llm.anthropic_adapter import AnthropicAdapter
from app.domains.brainstorm.adapter.outbound.llm.gemini_adapter import GeminiAdapter
from app.domains.brainstorm.adapter.outbound.llm.openai_adapter import OpenAiAdapter
from app.domains.brainstorm.application.port.llm_client_port import LlmClientPort
from app.domains.brainstorm.domain.value_object.stage import ModelProvider
from app.infrastructure.config.settings import Settings


class LlmFactory:
    """Provider별 어댑터 인스턴스를 캐싱하여 반환."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._cache: dict[ModelProvider, LlmClientPort] = {}

    def get(self, provider: ModelProvider) -> LlmClientPort:
        if provider in self._cache:
            return self._cache[provider]

        adapter = self._build(provider)
        self._cache[provider] = adapter
        return adapter

    def _build(self, provider: ModelProvider) -> LlmClientPort:
        if provider is ModelProvider.ANTHROPIC:
            if not self._settings.anthropic_api_key:
                raise AppException(500, "ANTHROPIC_API_KEY is not configured")
            return AnthropicAdapter(
                api_key=self._settings.anthropic_api_key,
                model=self._settings.anthropic_model,
            )
        if provider is ModelProvider.OPENAI:
            if not self._settings.openai_api_key:
                raise AppException(500, "OPENAI_API_KEY is not configured")
            return OpenAiAdapter(
                api_key=self._settings.openai_api_key,
                model=self._settings.openai_model,
            )
        if provider is ModelProvider.GOOGLE:
            if not self._settings.google_api_key:
                raise AppException(500, "GOOGLE_API_KEY is not configured")
            return GeminiAdapter(
                api_key=self._settings.google_api_key,
                model=self._settings.google_model,
            )
        raise AppException(500, f"Unknown provider: {provider}")
