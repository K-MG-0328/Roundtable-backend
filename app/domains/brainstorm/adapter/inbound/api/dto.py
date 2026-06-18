from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ProviderHealthDTO(BaseModel):
    provider: str
    configured: bool
    model: str


class ProvidersHealthDTO(BaseModel):
    all_configured: bool
    providers: list[ProviderHealthDTO]


class PersonaDTO(BaseModel):
    id: str
    name: str
    description: str
    suitable_for: str
    provider: str
    is_default_selected: bool
    is_synthesizer: bool


class StartSessionRequest(BaseModel):
    question: str = Field(..., min_length=1)
    selected_role_ids: list[str] = Field(default_factory=list)


class StartSessionResponse(BaseModel):
    session_id: str


class RoleResponseDTO(BaseModel):
    role_id: str
    model: str
    stage: str
    content: dict[str, Any]
    is_failed: bool
    error_message: str | None
    created_at: datetime


class SynthesisDTO(BaseModel):
    consensus: list[str]
    majority_view: list[str]
    open_disputes: list[str]
    recommendations: list[str]
    summary: str


class SessionDTO(BaseModel):
    id: str
    question: str
    selected_role_ids: list[str]
    status: str
    current_stage: str | None
    synthesis: SynthesisDTO | None
    error_message: str | None
    created_at: datetime
    expires_at: datetime
    responses: list[RoleResponseDTO]


class SessionSummaryDTO(BaseModel):
    id: str
    question: str
    status: str
    created_at: datetime
    synthesis_present: bool


class SessionListResponse(BaseModel):
    items: list[SessionSummaryDTO]
    next_cursor: str | None = None
