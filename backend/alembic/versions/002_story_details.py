"""story problem and register

Revision ID: 002
Revises: 001
Create Date: 2026-11-27
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("story_problem", sa.Text(), nullable=True))
    op.add_column(
        "orders",
        sa.Column("story_register", sa.String(16), nullable=False, server_default="life"),
    )


def downgrade() -> None:
    op.drop_column("orders", "story_register")
    op.drop_column("orders", "story_problem")
