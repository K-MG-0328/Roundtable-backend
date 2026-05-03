"""Mapper round-trip 테스트.

ORM ↔ Entity 변환에서 값이 깨지지 않는지 검증. JSONB 컬럼(content, synthesis,
selected_role_ids)이 dataclass와 dict 사이를 안전히 오가는지 특히 주의.
"""

import uuid
from datetime import datetime, timezone

from app.domains.brainstorm.domain.entity.role_response import RoleResponse
from app.domains.brainstorm.domain.entity.session import Session
from app.domains.brainstorm.domain.entity.synthesis import SynthesisResult
from app.domains.brainstorm.domain.value_object.stage import SessionStatus, Stage
from app.domains.brainstorm.infrastructure.mapper import (
    role_response_mapper,
    session_mapper,
)


def test_session_round_trip_without_synthesis() -> None:
    sid = str(uuid.uuid4())
    now = datetime.now(timezone.utc)
    original = Session(
        id=sid,
        question="질문",
        selected_role_ids=["proposer", "user_advocate", "synthesizer"],
        status=SessionStatus.RUNNING,
        current_stage=Stage.SELF_CRITIQUE,
        synthesis=None,
        error_message=None,
        created_at=now,
        expires_at=now,
    )

    orm = session_mapper.to_orm(original)
    restored = session_mapper.to_entity(orm)

    assert restored.id == sid
    assert restored.question == original.question
    assert restored.selected_role_ids == original.selected_role_ids
    assert restored.status is SessionStatus.RUNNING
    assert restored.current_stage is Stage.SELF_CRITIQUE
    assert restored.synthesis is None
    assert restored.error_message is None


def test_session_round_trip_with_synthesis() -> None:
    sid = str(uuid.uuid4())
    now = datetime.now(timezone.utc)
    synthesis = SynthesisResult(
        consensus=["c1", "c2"],
        majority_view=["m1"],
        open_disputes=["d1"],
        recommendations=["r1"],
        summary="요약",
    )
    original = Session(
        id=sid,
        question="질문",
        selected_role_ids=["proposer", "synthesizer"],
        status=SessionStatus.COMPLETED,
        current_stage=None,
        synthesis=synthesis,
        error_message=None,
        created_at=now,
        expires_at=now,
    )

    orm = session_mapper.to_orm(original)
    restored = session_mapper.to_entity(orm)

    assert restored.synthesis is not None
    assert restored.synthesis.consensus == ["c1", "c2"]
    assert restored.synthesis.majority_view == ["m1"]
    assert restored.synthesis.summary == "요약"
    assert restored.status is SessionStatus.COMPLETED


def test_session_round_trip_failed_status() -> None:
    sid = str(uuid.uuid4())
    now = datetime.now(timezone.utc)
    original = Session(
        id=sid,
        question="q",
        selected_role_ids=["proposer", "synthesizer"],
        status=SessionStatus.FAILED,
        current_stage=None,
        synthesis=None,
        error_message="LLM call failed",
        created_at=now,
        expires_at=now,
    )

    orm = session_mapper.to_orm(original)
    restored = session_mapper.to_entity(orm)

    assert restored.status is SessionStatus.FAILED
    assert restored.error_message == "LLM call failed"


def test_apply_to_orm_overwrites_mutable_fields() -> None:
    sid = str(uuid.uuid4())
    now = datetime.now(timezone.utc)
    original = Session(
        id=sid,
        question="원래 질문",
        selected_role_ids=["proposer"],
        status=SessionStatus.PENDING,
        current_stage=None,
        synthesis=None,
        error_message=None,
        created_at=now,
        expires_at=now,
    )
    orm = session_mapper.to_orm(original)

    updated = Session(
        id=sid,
        question="원래 질문",  # 변경 안 됨
        selected_role_ids=["proposer", "synthesizer"],
        status=SessionStatus.RUNNING,
        current_stage=Stage.GENERATION,
        synthesis=None,
        error_message=None,
        created_at=now,
        expires_at=now,
    )
    session_mapper.apply_to_orm(updated, orm)

    assert orm.status == SessionStatus.RUNNING.value
    assert orm.current_stage == Stage.GENERATION.value
    assert orm.selected_role_ids == ["proposer", "synthesizer"]


def test_role_response_round_trip() -> None:
    rid = str(uuid.uuid4())
    sid = str(uuid.uuid4())
    now = datetime.now(timezone.utc)
    original = RoleResponse(
        id=rid,
        session_id=sid,
        role_id="proposer",
        model="claude-sonnet-4-6",
        stage=Stage.GENERATION,
        content={
            "core_claim": "주장",
            "evidence": ["e1", "e2"],
            "nested": {"k": "v"},
        },
        is_failed=False,
        error_message=None,
        created_at=now,
    )

    orm = role_response_mapper.to_orm(original)
    restored = role_response_mapper.to_entity(orm)

    assert restored.id == rid
    assert restored.session_id == sid
    assert restored.role_id == "proposer"
    assert restored.model == "claude-sonnet-4-6"
    assert restored.stage is Stage.GENERATION
    assert restored.content == original.content
    assert restored.is_failed is False
    assert restored.error_message is None


def test_role_response_round_trip_failed() -> None:
    rid = str(uuid.uuid4())
    sid = str(uuid.uuid4())
    now = datetime.now(timezone.utc)
    original = RoleResponse(
        id=rid,
        session_id=sid,
        role_id="business_critic",
        model="gemini-2.0-flash",
        stage=Stage.SELF_CRITIQUE,
        content={},
        is_failed=True,
        error_message="rate limit exceeded",
        created_at=now,
    )

    orm = role_response_mapper.to_orm(original)
    restored = role_response_mapper.to_entity(orm)

    assert restored.is_failed is True
    assert restored.error_message == "rate limit exceeded"
    assert restored.content == {}
