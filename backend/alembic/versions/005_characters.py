"""clients, characters, and style portraits

Revision ID: 005
Revises: 004
Create Date: 2026-12-02
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "005"
down_revision: Union[str, None] = "004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("telegram_user_id", sa.BigInteger(), primary_key=True),
        sa.Column("first_name", sa.String(128), nullable=False, server_default=""),
        sa.Column("last_name", sa.String(128), nullable=True),
        sa.Column("username", sa.String(64), nullable=True),
        sa.Column("photo_url", sa.String(512), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_table(
        "characters",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("telegram_user_id", sa.BigInteger(), sa.ForeignKey("users.telegram_user_id"), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("age", sa.Integer(), nullable=True),
        sa.Column("photo_key", sa.String(512), nullable=False),
        sa.Column("character_bible", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_characters_telegram_user_id", "characters", ["telegram_user_id"])
    op.create_table(
        "character_looks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "character_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("characters.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("style_id", sa.String(64), nullable=False),
        sa.Column("image_key", sa.String(512), nullable=True),
        sa.Column(
            "status",
            sa.Enum("pending", "ready", "failed", name="look_status", native_enum=False),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("character_id", "style_id", name="uq_character_style"),
    )
    op.create_index("ix_character_looks_character_id", "character_looks", ["character_id"])
    op.add_column("orders", sa.Column("character_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_index("ix_orders_character_id", "orders", ["character_id"])
    op.create_foreign_key("fk_orders_character_id", "orders", "characters", ["character_id"], ["id"])


def downgrade() -> None:
    op.drop_constraint("fk_orders_character_id", "orders", type_="foreignkey")
    op.drop_index("ix_orders_character_id", table_name="orders")
    op.drop_column("orders", "character_id")
    op.drop_index("ix_character_looks_character_id", table_name="character_looks")
    op.drop_table("character_looks")
    op.drop_index("ix_characters_telegram_user_id", table_name="characters")
    op.drop_table("characters")
    op.drop_table("users")
