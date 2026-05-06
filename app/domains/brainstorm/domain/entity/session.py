from dataclasses import dataclass
from datetime import datetime

from app.domains.brainstorm.domain.entity.synthesis import SynthesisResult
from app.domains.brainstorm.domain.value_object.stage import SessionStatus, Stage


@dataclass
class Session:
    """브레인스토밍 세션의 상태와 메타데이터."""

    id: str | None
    question: str
    selected_role_ids: list[str]
    status: SessionStatus
    current_stage: Stage | None
    synthesis: SynthesisResult | None
    error_message: str | None
    created_at: datetime
    expires_at: datetime
    user_id: str | None = None
