from dataclasses import asdict
from uuid import UUID

from app.domains.brainstorm.domain.entity.session import Session
from app.domains.brainstorm.domain.entity.synthesis import SynthesisResult
from app.domains.brainstorm.domain.value_object.stage import SessionStatus, Stage
from app.domains.brainstorm.infrastructure.orm.session_orm import SessionORM


def to_entity(orm: SessionORM) -> Session:
    synthesis = None
    if orm.synthesis is not None:
        synthesis = SynthesisResult(**orm.synthesis)
    return Session(
        id=str(orm.id),
        question=orm.question,
        selected_role_ids=list(orm.selected_role_ids),
        status=SessionStatus(orm.status),
        current_stage=Stage(orm.current_stage) if orm.current_stage else None,
        synthesis=synthesis,
        error_message=orm.error_message,
        created_at=orm.created_at,
        expires_at=orm.expires_at,
        user_id=str(orm.user_id) if orm.user_id is not None else None,
    )


def to_orm(entity: Session) -> SessionORM:
    orm = SessionORM(
        question=entity.question,
        selected_role_ids=list(entity.selected_role_ids),
        status=entity.status.value,
        current_stage=entity.current_stage.value if entity.current_stage else None,
        synthesis=asdict(entity.synthesis) if entity.synthesis else None,
        error_message=entity.error_message,
        created_at=entity.created_at,
        expires_at=entity.expires_at,
        user_id=UUID(entity.user_id) if entity.user_id is not None else None,
    )
    if entity.id is not None:
        orm.id = UUID(entity.id)
    return orm


def apply_to_orm(entity: Session, orm: SessionORM) -> None:
    """기존 ORM 인스턴스에 entity 값을 덮어쓴다 (UPDATE 시)."""
    orm.question = entity.question
    orm.selected_role_ids = list(entity.selected_role_ids)
    orm.status = entity.status.value
    orm.current_stage = entity.current_stage.value if entity.current_stage else None
    orm.synthesis = asdict(entity.synthesis) if entity.synthesis else None
    orm.error_message = entity.error_message
    orm.expires_at = entity.expires_at
