"""Open family setup while a hero still has unused paid books."""

from alembic import op
from sqlalchemy import text

revision = "014"
down_revision = "013"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    connection.execute(text(
        "ALTER TABLE characters ADD COLUMN IF NOT EXISTS family_setup_open BOOLEAN NOT NULL DEFAULT false"
    ))
    connection.execute(text(
        """
        UPDATE characters SET family_setup_open = true
        WHERE id IN (
            SELECT character_id FROM subscriptions
            WHERE remaining > 0 AND character_id IS NOT NULL
        )
        OR id::text IN (
            SELECT payment.details -> 'heroes' ->> 0
            FROM payments AS payment
            LEFT JOIN credit_ledger AS ledger ON ledger.payment_id = payment.id
            WHERE payment.status = 'paid'
              AND payment.product IN ('single', 'book_3', 'book_5', 'book_10')
              AND payment.spent_on IS NULL
            GROUP BY payment.id
            HAVING payment.pack_size + COALESCE(SUM(ledger.delta_books), 0) > 0
        )
        """
    ))


def downgrade():
    op.drop_column("characters", "family_setup_open")
