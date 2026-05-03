"""2단계: 자기비판 프롬프트 빌더.

핵심: "당신이 쓴 답을 비판하라"가 아니라 "아래 답변의 약점을 찾으라"로 프레이밍.
출력은 JSON: {weakest_argument, unverified_assumptions, counter_examples, missing_perspectives}.
"""

import json

from app.domains.brainstorm.domain.value_object.role import Role

OUTPUT_SCHEMA_HINT = """반드시 아래 JSON 스키마로만 응답하세요.
{
  "weakest_argument": "이 답변에서 가장 약한 논거 한 가지",
  "unverified_assumptions": ["답변이 당연시한 검증되지 않은 전제 1", "..."],
  "counter_examples": ["반례 또는 다른 결과를 낳을 시나리오 1", "..."],
  "missing_perspectives": ["답변이 빠뜨린 중요한 관점 1", "..."]
}"""


def build_system_prompt(role: Role) -> str:
    return f"""당신은 비판적 검토자입니다.
페르소나: {role.persona_prompt}

{OUTPUT_SCHEMA_HINT}

가이드라인:
- 아래 답변은 '다른 사람'이 쓴 것입니다. 거리 두고 약점을 찾으세요.
- 칭찬은 금지. 설득력 있는 부분도 의심해 보세요.
- 추상적 비판("근거가 약함")보다 구체적 비판("X 가정이 핵심인데 검증 안 됨")을 적습니다.
"""


def build_user_prompt(question: str, original_answer: dict[str, object]) -> str:
    pretty = json.dumps(original_answer, ensure_ascii=False, indent=2)
    return f"""[원래 질문]
{question}

[검토할 답변]
{pretty}
"""
