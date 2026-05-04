import json

from anthropic import AsyncAnthropic
from anthropic.types import ToolChoiceToolParam, ToolParam

from app.domains.brainstorm.application.port.llm_client_port import LlmClientPort

# Anthropic Tool Use를 사용해 JSON 출력을 강제한다.
# input_schema는 임의의 JSON 객체를 허용 (스테이지별 schema는 prompt가 정의).
# 텍스트 모드 대비 JSON 문법 깨짐(`Expecting ',' delimiter` 등)을 거의 제거.
_RESPOND_TOOL_NAME = "respond_json"
_RESPOND_TOOL: ToolParam = {
    "name": _RESPOND_TOOL_NAME,
    "description": "프롬프트에 명시된 키와 값으로 구성된 JSON 객체로 응답하라.",
    "input_schema": {
        "type": "object",
        "properties": {},
        "additionalProperties": True,
    },
}
_RESPOND_TOOL_CHOICE: ToolChoiceToolParam = {"type": "tool", "name": _RESPOND_TOOL_NAME}


class AnthropicAdapter(LlmClientPort):
    def __init__(self, api_key: str, model: str) -> None:
        self._client = AsyncAnthropic(api_key=api_key)
        self._model = model

    @property
    def model_id(self) -> str:
        return self._model

    async def complete_json(
        self,
        system_prompt: str,
        user_prompt: str,
        max_output_tokens: int = 2048,
    ) -> str:
        response = await self._client.messages.create(
            model=self._model,
            max_tokens=max_output_tokens,
            system=system_prompt,
            tools=[_RESPOND_TOOL],
            tool_choice=_RESPOND_TOOL_CHOICE,
            messages=[{"role": "user", "content": user_prompt}],
        )
        for block in response.content:
            if block.type == "tool_use" and block.name == _RESPOND_TOOL_NAME:
                return json.dumps(block.input, ensure_ascii=False)
        # tool_choice를 강제했을 때 도달하면 안 되는 경로지만, SDK 응답 형태가
        # 바뀌었을 가능성에 대비해 텍스트 블록을 폴백으로 모은다.
        return "".join(block.text for block in response.content if block.type == "text")
