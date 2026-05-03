"""5단계: 종합 프롬프트 빌더.

모든 역할의 1·2·4단계 결과를 받아 합의/다수 의견/쟁점/권고로 구조화.
"""

import json

from app.domains.brainstorm.domain.value_object.role import Role

OUTPUT_SCHEMA_HINT = """반드시 아래 JSON 스키마로만 응답하세요.
{
  "summary": "전체 논의를 2~3문장으로 압축",
  "consensus": ["모든/대부분 역할이 동의한 사항 1", "..."],
  "majority_view": ["과반이 지지한 의견 1 (소수 의견과 다른 부분만 적기)", "..."],
  "open_disputes": ["의견이 갈린 쟁점 1 (어느 역할이 어느 입장인지 함께 적기)", "..."],
  "recommendations": ["사용자가 다음으로 취할 만한 행동 1", "..."]
}"""


def build_system_prompt(role: Role) -> str:
    return f"""{role.persona_prompt}

{OUTPUT_SCHEMA_HINT}

가이드라인:
- 억지 합의 금지. 의견이 갈렸으면 'open_disputes'에 그대로 옮기세요.
- 같은 표현이 여러 역할에서 반복되면 'consensus' 후보입니다.
- 'recommendations'는 사용자가 즉시 검토/실행할 수 있는 구체적 다음 단계여야 합니다.
"""


def build_user_prompt(
    question: str,
    role_outputs: list[dict[str, object]],
) -> str:
    return f"""[원래 질문]
{question}

[모든 역할의 응답 모음]
{json.dumps(role_outputs, ensure_ascii=False, indent=2)}
"""
