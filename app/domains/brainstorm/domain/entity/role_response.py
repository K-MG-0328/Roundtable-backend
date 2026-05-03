from dataclasses import dataclass
from datetime import datetime

from app.domains.brainstorm.domain.value_object.stage import Stage


@dataclass
class RoleResponse:
    """단일 역할이 특정 단계에서 생성한 응답."""

    id: str | None
    session_id: str
    role_id: str
    model: str
    stage: Stage
    content: dict[str, object]
    is_failed: bool
    error_message: str | None
    created_at: datetime
