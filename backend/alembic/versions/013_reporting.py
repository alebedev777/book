"""Reporting: order events, cost facts, order classification, payment is_test."""

import sqlalchemy as sa
from alembic import op

revision = "013"
down_revision = "012"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "order_events",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("order_id", sa.UUID(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=True),
        sa.Column("delivery_status", sa.String(length=16), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("meta", sa.dialects.postgresql.JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_order_events_order_id", "order_events", ["order_id"])

    op.create_table(
        "order_cost_facts",
        sa.Column("order_id", sa.UUID(), nullable=False),
        sa.Column("total_cost", sa.Numeric(12, 6), nullable=True),
        sa.Column("currency", sa.String(length=8), server_default="USD", nullable=False),
        sa.Column("source", sa.String(length=16), server_default="langfuse", nullable=False),
        sa.Column("synced_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("order_id"),
    )

    op.create_table(
        "manager_digest_state",
        sa.Column("key", sa.String(length=64), nullable=False),
        sa.Column("last_value", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("key"),
    )

    op.add_column(
        "orders",
        sa.Column("book_format", sa.String(length=8), nullable=True),
    )
    op.add_column(
        "orders",
        sa.Column("book_basis", sa.String(length=16), nullable=True),
    )
    op.add_column(
        "payments",
        sa.Column("is_test", sa.Boolean(), server_default="false", nullable=False),
    )

    op.execute(
        """
        UPDATE orders SET book_format = 'mini', book_basis = 'free'
        WHERE is_gift = true OR source = 'free'
        """
    )
    op.execute(
        """
        UPDATE orders SET book_format = 'full', book_basis = 'subscription'
        WHERE book_basis IS NULL AND source = 'subscription'
        """
    )
    op.execute(
        """
        UPDATE orders SET book_format = 'full', book_basis = 'single'
        WHERE book_basis IS NULL AND source = 'single'
        """
    )
    op.execute(
        """
        UPDATE orders SET book_format = 'full', book_basis = 'balance'
        WHERE book_basis IS NULL
        """
    )
    op.execute(
        """
        UPDATE payments SET is_test = true
        WHERE provider = 'pilot' AND status = 'paid'
        """
    )


def downgrade():
    op.drop_column("payments", "is_test")
    op.drop_column("orders", "book_basis")
    op.drop_column("orders", "book_format")
    op.drop_table("manager_digest_state")
    op.drop_table("order_cost_facts")
    op.drop_index("ix_order_events_order_id", table_name="order_events")
    op.drop_table("order_events")