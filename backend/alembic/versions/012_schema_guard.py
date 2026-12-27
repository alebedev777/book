"""Cover create_all leftovers: missing columns, data-fix, client_messages."""

from alembic import op

from app.schema_upgrade import ensure_current_schema

revision = "012"
down_revision = "011"
branch_labels = None
depends_on = None


def upgrade():
    ensure_current_schema(op.get_bind())


def downgrade():
    pass
