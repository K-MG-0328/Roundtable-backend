from abc import ABC, abstractmethod


class LlmClientPort(ABC):
    """LLM 호출의 단일 진입점.

    각 어댑터(Anthropic/OpenAI/Gemini)는 SDK 차이를 흡수하여 동일한 시그니처를 노출한다.
    JSON 응답을 강제하려면 호출자가 system_prompt에 스키마를 명시하면 된다.
    """

    @abstractmethod
    async def complete_json(
        self,
        system_prompt: str,
        user_prompt: str,
        max_output_tokens: int = 2048,
    ) -> str:
        """프롬프트를 보내고 모델의 응답 텍스트(원시)를 반환한다.

        파싱은 호출자가 책임진다 (모델별 JSON 추출 안정화 위함).
        """
        raise NotImplementedError

    @property
    @abstractmethod
    def model_id(self) -> str:
        """이 어댑터가 사용하는 모델 식별자."""
        raise NotImplementedError
