"""create brainstorm tables

Revision ID: 20260503_0001
Revises:
Create Date: 2026-05-03 22:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20260503_0001"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "brainstorm_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("selected_role_ids", postgresql.JSONB(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("current_stage", sa.String(length=32), nullable=True),
        sa.Column("synthesis", postgresql.JSONB(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_brainstorm_sessions_expires_at",
        "brainstorm_sessions",
        ["expires_at"],
    )

    op.create_table(
        "brainstorm_role_responses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role_id", sa.String(length=64), nullable=False),
        sa.Column("model", sa.String(length=128), nullable=False),
        sa.Column("stage", sa.String(length=32), nullable=False),
        sa.Column("content", postgresql.JSONB(), nullable=False),
        sa.Column("is_failed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["session_id"], ["brainstorm_sessions.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("session_id", "role_id", "stage", name="uq_session_role_stage"),
    )
    op.create_index(
        "ix_brainstorm_role_responses_session_id",
        "brainstorm_role_responses",
        ["session_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_brainstorm_role_responses_session_id",
        table_name="brainstorm_role_responses",
    )
    op.drop_table("brainstorm_role_responses")
    op.drop_index(
        "ix_brainstorm_sessions_expires_at",
        table_name="brainstorm_sessions",
    )
    op.drop_table("brainstorm_sessions")
