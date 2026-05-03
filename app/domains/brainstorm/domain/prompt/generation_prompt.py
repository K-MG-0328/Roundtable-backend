"""1단계: 독립 생성 프롬프트 빌더.

각 모델에 동일한 질문을 던지되, 페르소나만 다르게. 다른 모델 답을 보지 않음.
출력은 JSON: {core_claim, evidence, assumptions, limits}.
"""

from app.domains.brainstorm.domain.value_object.role import Role

OUTPUT_SCHEMA_HINT = """반드시 아래 JSON 스키마로만 응답하세요. 다른 텍스트를 추가하지 마세요.
{
  "core_claim": "한 문장으로 핵심 주장",
  "evidence": ["근거 1", "근거 2", "..."],
  "assumptions": ["검증되지 않은 전제 1", "..."],
  "limits": ["답변의 한계나 적용 범위 1", "..."]
}"""


def build_system_prompt(role: Role) -> str:
    return f"""{role.persona_prompt}

{OUTPUT_SCHEMA_HINT}

가이드라인:
- 다른 사람의 답은 모릅니다. 당신의 시각으로 독립적으로 답하세요.
- core_claim은 단정적이되, assumptions와 limits로 솔직하게 경계를 그립니다.
- evidence는 검증 가능한 형태로 적습니다 (관측, 데이터, 사례, 논리).
"""


def build_user_prompt(question: str) -> str:
    return f"""다음 질문에 답하세요.

[질문]
{question}
"""
