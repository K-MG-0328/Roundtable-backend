from dataclasses import dataclass

from app.domains.brainstorm.domain.value_object.stage import ModelProvider


@dataclass(frozen=True)
class Role:
    """역할(페르소나) 정의. 도메인 카테고리/모델 매핑/페르소나 프롬프트를 보관."""

    id: str
    name: str
    description: str
    suitable_for: str
    provider: ModelProvider
    persona_prompt: str
    is_default_selected: bool
    is_synthesizer: bool = False
