"""marks on client forum threads

Revision ID: 008
Revises: 007
Create Date: 2026-12-11
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "008"
down_revision: Union[str, None] = "007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if "client_threads" not in set(sa.inspect(bind).get_table_names()):
        return
    columns = {column["name"] for column in sa.inspect(bind).get_columns("client_threads")}
    if "reported_problem" not in columns:
        op.add_column(
            "client_threads",
            sa.Column("reported_problem", sa.Boolean(), nullable=False, server_default=sa.false()),
        )
    if "sent_suggestion" not in columns:
        op.add_column(
            "client_threads",
            sa.Column("sent_suggestion", sa.Boolean(), nullable=False, server_default=sa.false()),
        )


def downgrade() -> None:
    op.drop_column("client_threads", "sent_suggestion")
    op.drop_column("client_threads", "reported_problem")
