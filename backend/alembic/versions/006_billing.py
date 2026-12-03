"""book credits, referrals, delivery, client insights

Revision ID: 006
Revises: 005
Create Date: 2026-12-03
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "006"
down_revision: Union[str, None] = "005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _tables() -> set[str]:
    bind = op.get_bind()
    return set(sa.inspect(bind).get_table_names())


def upgrade() -> None:
    from app.schema_patches import apply_schema_patches

    apply_schema_patches(op.get_bind())

    if "payments" not in _tables():
        op.create_table(
            "payments",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column("telegram_user_id", sa.BigInteger(), sa.ForeignKey("users.telegram_user_id"), nullable=False),
            sa.Column("pack_size", sa.Integer(), nullable=False),
            sa.Column("amount_minor", sa.Integer(), nullable=False),
            sa.Column("currency", sa.String(8), nullable=False, server_default="RUB"),
            sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
            sa.Column("provider", sa.String(32), nullable=False, server_default="manual"),
            sa.Column("provider_payment_id", sa.String(128), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_payments_telegram_user_id", "payments", ["telegram_user_id"])

    if "credit_ledger" not in _tables():
        op.create_table(
            "credit_ledger",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column("telegram_user_id", sa.BigInteger(), sa.ForeignKey("users.telegram_user_id"), nullable=False),
            sa.Column("delta_books", sa.Integer(), nullable=False),
            sa.Column("amount_minor", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("reason", sa.String(32), nullable=False),
            sa.Column("payment_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("payments.id"), nullable=True),
            sa.Column("order_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("orders.id"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index("ix_credit_ledger_telegram_user_id", "credit_ledger", ["telegram_user_id"])
        op.create_index("ix_credit_ledger_order_id", "credit_ledger", ["order_id"])

    if "referral_rewards" not in _tables():
        op.create_table(
            "referral_rewards",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column("referrer_id", sa.BigInteger(), sa.ForeignKey("users.telegram_user_id"), nullable=False),
            sa.Column("referee_id", sa.BigInteger(), sa.ForeignKey("users.telegram_user_id"), nullable=False),
            sa.Column("books_granted", sa.Integer(), nullable=False),
            sa.Column("payment_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("payments.id"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.UniqueConstraint("referee_id", name="uq_referral_referee"),
        )
        op.create_index("ix_referral_rewards_referrer_id", "referral_rewards", ["referrer_id"])

    if "client_insights" not in _tables():
        op.create_table(
            "client_insights",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column("telegram_user_id", sa.BigInteger(), nullable=False),
            sa.Column("order_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("orders.id"), nullable=False),
            sa.Column("door_id", sa.String(32), nullable=True),
            sa.Column("theme_id", sa.String(64), nullable=True),
            sa.Column("problem_text", sa.Text(), nullable=True),
            sa.Column("analysis", sa.Text(), nullable=False, server_default=""),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.UniqueConstraint("order_id", name="uq_client_insight_order"),
        )
        op.create_index("ix_client_insights_telegram_user_id", "client_insights", ["telegram_user_id"])

    if "client_profiles" not in _tables():
        op.create_table(
            "client_profiles",
            sa.Column("telegram_user_id", sa.BigInteger(), sa.ForeignKey("users.telegram_user_id"), primary_key=True),
            sa.Column("summary", sa.Text(), nullable=False, server_default=""),
            sa.Column("themes", postgresql.JSONB(), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("last_suggestion_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_suggestion_text", sa.Text(), nullable=True),
        )


def downgrade() -> None:
    op.drop_table("client_profiles")
    op.drop_index("ix_client_insights_telegram_user_id", table_name="client_insights")
    op.drop_table("client_insights")
    op.drop_index("ix_referral_rewards_referrer_id", table_name="referral_rewards")
    op.drop_table("referral_rewards")
    op.drop_index("ix_credit_ledger_order_id", table_name="credit_ledger")
    op.drop_index("ix_credit_ledger_telegram_user_id", table_name="credit_ledger")
    op.drop_table("credit_ledger")
    op.drop_index("ix_payments_telegram_user_id", table_name="payments")
    op.drop_table("payments")
    op.drop_constraint("fk_users_referred_by", "users", type_="foreignkey")
    op.drop_index("uq_users_referral_code", table_name="users")
    op.drop_column("users", "amount_paid_minor")
    op.drop_column("users", "books_purchased")
    op.drop_column("users", "books_balance")
    op.drop_column("users", "referred_by_user_id")
    op.drop_column("users", "referral_code")
    op.drop_column("orders", "delivery_attempts")
    op.drop_column("orders", "delivery_status")
