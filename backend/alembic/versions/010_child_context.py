"""Child profiles, close people and immutable order context."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "010"
down_revision = "009"
branch_labels = None
depends_on = None


def upgrade():
    for table, column in (("characters", "context"), ("orders", "child_context")):
        columns = {
            item["name"] for item in sa.inspect(op.get_bind()).get_columns(table)
        }
        if column not in columns:
            op.add_column(table, sa.Column(column, JSONB, nullable=True))


def downgrade():
    op.drop_column("orders", "child_context")
    op.drop_column("characters", "context")
