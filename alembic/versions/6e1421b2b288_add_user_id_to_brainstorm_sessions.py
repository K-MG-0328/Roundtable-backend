"""add user_id to brainstorm_sessions

Revision ID: 6e1421b2b288
Revises: 840dd3798a01
Create Date: 2026-05-05 17:50:10.257441

"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '6e1421b2b288'
down_revision: Union[str, Sequence[str], None] = '840dd3798a01'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('brainstorm_sessions', sa.Column('user_id', sa.UUID(), nullable=True))
    op.create_foreign_key(
        'fk_brainstorm_sessions_user_id',
        'brainstorm_sessions',
        'users',
        ['user_id'],
        ['id'],
        ondelete='SET NULL',
    )
    op.execute(
        "CREATE INDEX ix_brainstorm_sessions_user_id_created_at "
        "ON brainstorm_sessions (user_id, created_at DESC) "
        "WHERE user_id IS NOT NULL"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_brainstorm_sessions_user_id_created_at")
    op.drop_constraint(
        'fk_brainstorm_sessions_user_id', 'brainstorm_sessions', type_='foreignkey'
    )
    op.drop_column('brainstorm_sessions', 'user_id')
