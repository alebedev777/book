"""widen who and scene so a client can write their own

Revision ID: 004
Revises: 003
Create Date: 2026-11-28
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "004"
down_revision: Union[str, None] = "003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "orders",
        "story_who",
        existing_type=sa.String(32),
        type_=sa.String(160),
        existing_nullable=True,
    )
    op.alter_column(
        "orders",
        "story_scene",
        existing_type=sa.String(16),
        type_=sa.String(160),
        existing_nullable=True,
    )


def downgrade() -> None:
    op.alter_column(
        "orders",
        "story_scene",
        existing_type=sa.String(160),
        type_=sa.String(16),
        existing_nullable=True,
    )
    op.alter_column(
        "orders",
        "story_who",
        existing_type=sa.String(160),
        type_=sa.String(32),
        existing_nullable=True,
    )
