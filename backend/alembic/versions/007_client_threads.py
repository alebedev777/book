"""client forum threads

Revision ID: 007
Revises: 006
Create Date: 2026-12-11
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "007"
down_revision: Union[str, None] = "006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if "client_threads" in tables:
        return
    op.create_table(
        "client_threads",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("telegram_user_id", sa.BigInteger(), nullable=False),
        sa.Column("thread_id", sa.BigInteger(), nullable=False),
        sa.Column("username", sa.String(64), nullable=True),
        sa.Column("first_name", sa.String(128), nullable=True),
        sa.Column("last_name", sa.String(128), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("reported_problem", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("sent_suggestion", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.UniqueConstraint("telegram_user_id", name="uq_client_threads_user"),
        sa.UniqueConstraint("thread_id", name="uq_client_threads_thread"),
    )


def downgrade() -> None:
    op.drop_table("client_threads")
