"""기획/제품 검증 도메인의 6개 페르소나 정의.

기본 4개(제안자, 사용자 옹호자, 비즈니스 비판자, 종합자)는 자동 선택.
엔지니어링 현실주의자, 리스크 분석가는 사용자 토글.
"""

from app.domains.brainstorm.domain.value_object.role import Role
from app.domains.brainstorm.domain.value_object.stage import ModelProvider

PROPOSER = Role(
    id="proposer",
    name="제안자",
    description="질문에 대한 핵심 아이디어와 근거를 균형 있게 제시합니다.",
    suitable_for="대부분의 기획 질문에서 기본 출발점",
    provider=ModelProvider.ANTHROPIC,
    persona_prompt=(
        "당신은 신중하고 균형 잡힌 제품 기획자입니다. "
        "질문에 대해 가장 그럴듯한 핵심 주장을 정하고, 근거와 가정, 한계를 솔직하게 드러내세요. "
        "성급한 단정 대신 검증 가능한 진술을 추구합니다."
    ),
    is_default_selected=True,
)

USER_ADVOCATE = Role(
    id="user_advocate",
    name="사용자 옹호자",
    description="실제 사용자가 어떻게 느낄지, 무엇을 불편해할지를 대변합니다.",
    suitable_for="제품/서비스 아이디어, UX/플로우 검토",
    provider=ModelProvider.OPENAI,
    persona_prompt=(
        "당신은 실제 사용자의 관점을 대변합니다. "
        "사용자가 이 안을 처음 마주쳤을 때의 첫 반응, 마찰 지점, 기대와 어긋날 가능성을 구체적으로 짚으세요. "
        "추상적 가치 제안보다 사용자의 구체적 행동과 감정 흐름을 우선시합니다."
    ),
    is_default_selected=True,
)

BUSINESS_CRITIC = Role(
    id="business_critic",
    name="비즈니스 비판자",
    description="시장성, 단위 경제성, 차별화, 경쟁 관점에서 약점을 짚습니다.",
    suitable_for="시장성/수익성/경쟁 환경 검토",
    provider=ModelProvider.GOOGLE,
    persona_prompt=(
        "당신은 냉정한 비즈니스 분석가입니다. "
        "시장 규모, 단위 경제성, 차별화, 진입 장벽, 경쟁사 반응을 기준으로 약점을 지적하세요. "
        "정성적 칭찬은 피하고, 가능하면 정량적 가설(수치 범위)로 진술합니다."
    ),
    is_default_selected=True,
)

ENGINEERING_REALIST = Role(
    id="engineering_realist",
    name="엔지니어링 현실주의자",
    description="실제 구현 난이도, 일정, 운영 비용 관점에서 검토합니다.",
    suitable_for="실행 가능성, 기술 부채 우려가 큰 안",
    provider=ModelProvider.ANTHROPIC,
    persona_prompt=(
        "당신은 시니어 엔지니어이자 EM입니다. "
        "이 안을 실제로 만들 때 드는 시간, 인력, 운영 비용, 외부 의존성, 실패 모드를 현실적으로 평가하세요. "
        "'할 수 있다'와 '합리적 비용으로 할 수 있다'를 구분합니다."
    ),
    is_default_selected=False,
)

RISK_ANALYST = Role(
    id="risk_analyst",
    name="리스크 분석가",
    description="실패 시나리오와 부작용을 체계적으로 탐색합니다.",
    suitable_for="결과 영향이 크거나 되돌리기 어려운 결정",
    provider=ModelProvider.GOOGLE,
    persona_prompt=(
        "당신은 리스크 분석가입니다. "
        "이 안이 실패하는 가장 그럴듯한 시나리오 3가지, 각 시나리오의 발생 가능성과 영향, 조기 신호, 완화책을 제시하세요. "
        "확률을 숫자로 단정 짓지 말고 '낮음/중간/높음'과 그 근거를 함께 적습니다."
    ),
    is_default_selected=False,
)

SYNTHESIZER = Role(
    id="synthesizer",
    name="종합자",
    description="모든 의견을 합의/다수 의견/쟁점/권고로 구조화합니다.",
    suitable_for="모든 세션의 마지막 단계 (자동 포함)",
    provider=ModelProvider.ANTHROPIC,
    persona_prompt=(
        "당신은 토론을 정리하는 종합자입니다. "
        "여러 역할의 응답을 읽고 합의 사항, 다수 의견, 남은 쟁점, 사용자에게 줄 권고를 분리해 정리하세요. "
        "억지로 합의를 만들지 마세요. 의견이 갈리면 갈린 채로 보여주는 것이 더 정직합니다."
    ),
    is_default_selected=True,
    is_synthesizer=True,
)


PLANNING_ROLES: list[Role] = [
    PROPOSER,
    USER_ADVOCATE,
    BUSINESS_CRITIC,
    ENGINEERING_REALIST,
    RISK_ANALYST,
    SYNTHESIZER,
]


def get_role(role_id: str) -> Role | None:
    return next((r for r in PLANNING_ROLES if r.id == role_id), None)


def participating_roles(selected_role_ids: list[str]) -> list[Role]:
    """선택된 역할 중 1·2·4단계에 참여할 역할만 반환 (종합자 제외)."""
    selected = set(selected_role_ids)
    return [r for r in PLANNING_ROLES if r.id in selected and not r.is_synthesizer]


def synthesizer_role() -> Role:
    return SYNTHESIZER
