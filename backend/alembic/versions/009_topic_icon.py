"""one topic icon and a support-pending flag

Revision ID: 009
Revises: 008
Create Date: 2026-12-11
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "009"
down_revision: Union[str, None] = "008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if "users" in tables:
        columns = {column["name"] for column in sa.inspect(bind).get_columns("users")}
        if "support_pending" not in columns:
            op.add_column(
                "users",
                sa.Column("support_pending", sa.Boolean(), nullable=False, server_default=sa.false()),
            )
    if "client_threads" in tables:
        columns = {column["name"] for column in sa.inspect(bind).get_columns("client_threads")}
        if "topic_mark" not in columns:
            op.add_column("client_threads", sa.Column("topic_mark", sa.String(16), nullable=True))


def downgrade() -> None:
    op.drop_column("client_threads", "topic_mark")
    op.drop_column("users", "support_pending")
