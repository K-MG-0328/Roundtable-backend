from app.domains.brainstorm.domain.persona.planning_personas import PLANNING_ROLES
from app.domains.brainstorm.domain.value_object.role import Role


class ListPersonasUseCase:
    """현재는 기획 도메인 한 개뿐. 도메인 추가 시 인자로 분기."""

    async def execute(self) -> list[Role]:
        return list(PLANNING_ROLES)
