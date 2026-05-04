"""LLM 어댑터 단위 테스트.

각 SDK의 클라이언트를 monkeypatch해서 (a) 어댑터가 system_prompt와 user_prompt를
SDK 호출에 정확히 전달하는지 (b) SDK의 응답 객체 구조에서 텍스트를 옳게 추출하는지
검증한다. 실제 네트워크 호출은 발생하지 않는다.
"""

from typing import Any

import pytest

from app.domains.brainstorm.adapter.outbound.llm.anthropic_adapter import (
    AnthropicAdapter,
)
from app.domains.brainstorm.adapter.outbound.llm.gemini_adapter import GeminiAdapter
from app.domains.brainstorm.adapter.outbound.llm.openai_adapter import OpenAiAdapter

# --- Anthropic ---


class _FakeAnthropicTextBlock:
    type = "text"

    def __init__(self, text: str) -> None:
        self.text = text


class _FakeAnthropicNonTextBlock:
    type = "thinking"


class _FakeAnthropicToolUseBlock:
    type = "tool_use"

    def __init__(self, name: str, input_obj: dict[str, Any]) -> None:
        self.name = name
        self.input = input_obj


class _FakeAnthropicMessage:
    def __init__(self, blocks: list[Any]) -> None:
        self.content = blocks


class _FakeAnthropicMessages:
    def __init__(self, blocks: list[Any] | None = None) -> None:
        self.create_kwargs: dict[str, Any] = {}
        self._blocks = blocks or [
            _FakeAnthropicNonTextBlock(),
            _FakeAnthropicToolUseBlock("respond_json", {"core_claim": "answer"}),
        ]

    async def create(self, **kwargs: Any) -> _FakeAnthropicMessage:
        self.create_kwargs = kwargs
        return _FakeAnthropicMessage(self._blocks)


class _FakeAnthropicClient:
    def __init__(self, blocks: list[Any] | None = None) -> None:
        self.messages = _FakeAnthropicMessages(blocks)


@pytest.mark.asyncio
async def test_anthropic_adapter_uses_tool_use_to_force_json(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_client = _FakeAnthropicClient()
    monkeypatch.setattr(
        "app.domains.brainstorm.adapter.outbound.llm.anthropic_adapter.AsyncAnthropic",
        lambda **_: fake_client,
    )

    adapter = AnthropicAdapter(api_key="key", model="claude-sonnet-4-6")
    result = await adapter.complete_json("SYS", "USR", max_output_tokens=512)

    assert result == '{"core_claim": "answer"}'
    kw = fake_client.messages.create_kwargs
    assert kw["model"] == "claude-sonnet-4-6"
    assert kw["max_tokens"] == 512
    assert kw["system"] == "SYS"
    assert kw["messages"] == [{"role": "user", "content": "USR"}]
    assert kw["tool_choice"] == {"type": "tool", "name": "respond_json"}
    assert len(kw["tools"]) == 1
    tool = kw["tools"][0]
    assert tool["name"] == "respond_json"
    assert tool["input_schema"]["type"] == "object"
    assert tool["input_schema"]["additionalProperties"] is True


@pytest.mark.asyncio
async def test_anthropic_adapter_falls_back_to_text_when_no_tool_use(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    blocks = [_FakeAnthropicTextBlock('{"x": 1}')]
    fake_client = _FakeAnthropicClient(blocks=blocks)
    monkeypatch.setattr(
        "app.domains.brainstorm.adapter.outbound.llm.anthropic_adapter.AsyncAnthropic",
        lambda **_: fake_client,
    )

    adapter = AnthropicAdapter(api_key="key", model="claude-test")
    result = await adapter.complete_json("S", "U")

    assert result == '{"x": 1}'


def test_anthropic_adapter_exposes_model_id() -> None:
    adapter = AnthropicAdapter.__new__(AnthropicAdapter)
    adapter._model = "claude-test"  # type: ignore[attr-defined]
    assert adapter.model_id == "claude-test"


# --- OpenAI ---


class _FakeOpenAIMessage:
    def __init__(self, content: str | None) -> None:
        self.content = content


class _FakeOpenAIChoice:
    def __init__(self, content: str | None) -> None:
        self.message = _FakeOpenAIMessage(content)


class _FakeOpenAIResponse:
    def __init__(self, content: str | None) -> None:
        self.choices = [_FakeOpenAIChoice(content)]


class _FakeOpenAICompletions:
    def __init__(self) -> None:
        self.kwargs: dict[str, Any] = {}

    async def create(self, **kwargs: Any) -> _FakeOpenAIResponse:
        self.kwargs = kwargs
        return _FakeOpenAIResponse('{"x": 1}')


class _FakeOpenAIChat:
    def __init__(self) -> None:
        self.completions = _FakeOpenAICompletions()


class _FakeOpenAIClient:
    def __init__(self) -> None:
        self.chat = _FakeOpenAIChat()


@pytest.mark.asyncio
async def test_openai_adapter_uses_json_object_response_format(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_client = _FakeOpenAIClient()
    monkeypatch.setattr(
        "app.domains.brainstorm.adapter.outbound.llm.openai_adapter.AsyncOpenAI",
        lambda **_: fake_client,
    )

    adapter = OpenAiAdapter(api_key="key", model="gpt-test")
    result = await adapter.complete_json("SYS", "USR", max_output_tokens=1024)

    assert result == '{"x": 1}'
    assert fake_client.chat.completions.kwargs["response_format"] == {"type": "json_object"}
    assert fake_client.chat.completions.kwargs["max_tokens"] == 1024
    assert fake_client.chat.completions.kwargs["model"] == "gpt-test"
    assert fake_client.chat.completions.kwargs["messages"] == [
        {"role": "system", "content": "SYS"},
        {"role": "user", "content": "USR"},
    ]


@pytest.mark.asyncio
async def test_openai_adapter_returns_empty_when_content_is_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _NoneContentCompletions(_FakeOpenAICompletions):
        async def create(self, **kwargs: Any) -> _FakeOpenAIResponse:
            self.kwargs = kwargs
            return _FakeOpenAIResponse(None)

    fake_chat = _FakeOpenAIChat()
    fake_chat.completions = _NoneContentCompletions()

    class _C:
        chat = fake_chat

    monkeypatch.setattr(
        "app.domains.brainstorm.adapter.outbound.llm.openai_adapter.AsyncOpenAI",
        lambda **_: _C(),
    )
    adapter = OpenAiAdapter(api_key="k", model="m")
    assert await adapter.complete_json("s", "u") == ""


# --- Gemini ---


class _FakeGeminiResponse:
    def __init__(self, text: str | None) -> None:
        self.text = text


class _FakeGeminiAioModels:
    def __init__(self) -> None:
        self.kwargs: dict[str, Any] = {}

    async def generate_content(self, **kwargs: Any) -> _FakeGeminiResponse:
        self.kwargs = kwargs
        return _FakeGeminiResponse('{"y": 2}')


class _FakeGeminiAio:
    def __init__(self) -> None:
        self.models = _FakeGeminiAioModels()


class _FakeGeminiClient:
    def __init__(self, **_: Any) -> None:
        self.aio = _FakeGeminiAio()


@pytest.mark.asyncio
async def test_gemini_adapter_passes_system_instruction_in_config(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeGeminiClient()
    monkeypatch.setattr(
        "app.domains.brainstorm.adapter.outbound.llm.gemini_adapter.genai.Client",
        lambda **_: fake,
    )

    adapter = GeminiAdapter(api_key="key", model="gemini-test")
    result = await adapter.complete_json("SYS", "USR", max_output_tokens=2048)

    assert result == '{"y": 2}'
    kwargs = fake.aio.models.kwargs
    assert kwargs["model"] == "gemini-test"
    assert kwargs["contents"] == "USR"
    cfg = kwargs["config"]
    assert cfg.system_instruction == "SYS"
    assert cfg.response_mime_type == "application/json"
    assert cfg.max_output_tokens == 2048
