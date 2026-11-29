"""door, who and scene on orders

Revision ID: 003
Revises: 002
Create Date: 2026-11-28
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "003"
down_revision: Union[str, None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("door_id", sa.String(32), nullable=True))
    op.add_column("orders", sa.Column("story_who", sa.String(160), nullable=True))
    op.add_column("orders", sa.Column("story_scene", sa.String(160), nullable=True))


def downgrade() -> None:
    op.drop_column("orders", "story_scene")
    op.drop_column("orders", "story_who")
    op.drop_column("orders", "door_id")
