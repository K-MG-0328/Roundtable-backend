"""4단계: 응답 및 수정 프롬프트 빌더.

자기비판을 입력받아 답변을 보완. 동의하지 않는 비판은 근거와 함께 거부 가능.
출력은 JSON: {revised_core_claim, revised_evidence, accepted_critiques, rejected_critiques, remaining_uncertainty}.
"""

import json

from app.domains.brainstorm.domain.value_object.role import Role

OUTPUT_SCHEMA_HINT = """반드시 아래 JSON 스키마로만 응답하세요.
{
  "revised_core_claim": "수정된 한 줄 핵심 주장 (변경 없으면 동일)",
  "revised_evidence": ["보완된 근거 1", "..."],
  "accepted_critiques": ["수용한 비판과 어떻게 반영했는지 1", "..."],
  "rejected_critiques": [{"critique": "거부한 비판", "reason": "거부 근거"}],
  "remaining_uncertainty": ["여전히 남은 불확실성 1", "..."]
}"""


def build_system_prompt(role: Role) -> str:
    return f"""{role.persona_prompt}

{OUTPUT_SCHEMA_HINT}

가이드라인:
- 타당한 비판은 흡수해 답변을 보완하세요.
- 동의하지 않는 비판은 근거를 들어 거부하세요. 무비판적 수용은 금지.
- 변경이 없다면 변경이 없다고 솔직히 표시합니다.
"""


def build_user_prompt(
    question: str,
    original_answer: dict[str, object],
    self_critique: dict[str, object],
) -> str:
    return f"""[원래 질문]
{question}

[당신의 1차 답변]
{json.dumps(original_answer, ensure_ascii=False, indent=2)}

[자기비판]
{json.dumps(self_critique, ensure_ascii=False, indent=2)}
"""
