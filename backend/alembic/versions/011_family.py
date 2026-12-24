"""Family products and book snapshots."""

from alembic import op
from sqlalchemy import text

from app.models.pilot import PrintRequest, Subscription, VideoEntry
from app.schema_patches import PILOT_COLUMNS, apply_pilot_schema

revision = "011"
down_revision = "010"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    for model in (Subscription, VideoEntry, PrintRequest):
        model.__table__.create(connection, checkfirst=True)
    apply_pilot_schema(connection)


def downgrade():
    for model in (PrintRequest, VideoEntry, Subscription):
        model.__table__.drop(op.get_bind(), checkfirst=True)
    for table, columns in PILOT_COLUMNS.items():
        for column in columns:
            op.execute(text(f"ALTER TABLE {table} DROP COLUMN IF EXISTS {column.split()[0]}"))
