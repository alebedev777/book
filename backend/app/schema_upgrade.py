"""Идемпотентные правки схемы, которые раньше делали create_all и schema_patches."""

import secrets

from sqlalchemy import inspect, text
from sqlalchemy.engine import Connection

PILOT_COLUMNS = {
    "users": ["free_after TIMESTAMPTZ", "video_balance INTEGER NOT NULL DEFAULT 0"],
    "payments": [
        "product VARCHAR(24)",
        "details JSONB",
        "spent_on UUID UNIQUE REFERENCES orders(id)",
        "is_test BOOLEAN NOT NULL DEFAULT false",
    ],
    "characters": ["portraits JSONB", "family_setup_open BOOLEAN NOT NULL DEFAULT false"],
    "orders": [
        "source VARCHAR(16)",
        "request_key VARCHAR(128) UNIQUE",
        "model_profile JSONB",
        "deliver_at TIMESTAMPTZ",
        "print_key VARCHAR(512)",
        "video_state VARCHAR(16)",
        "book_format VARCHAR(8)",
        "book_basis VARCHAR(16)",
    ],
}


def _tables(connection: Connection) -> set[str]:
    return set(inspect(connection).get_table_names())


def apply_legacy_columns(connection: Connection) -> None:
    tables = _tables(connection)
    if "characters" in tables:
        connection.execute(text("ALTER TABLE characters ADD COLUMN IF NOT EXISTS context JSONB"))
    if "orders" in tables:
        connection.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS child_context JSONB"))
        connection.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS cover_key VARCHAR(512)"))
        connection.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS is_gift BOOLEAN NOT NULL DEFAULT false"))
        connection.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS gift_refunded BOOLEAN NOT NULL DEFAULT false"))
        connection.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS theme_voice_keys JSONB"))
        connection.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS delivery_status VARCHAR(16)"))
        connection.execute(
            text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS delivery_attempts INTEGER NOT NULL DEFAULT 0")
        )
    if "users" in tables:
        connection.execute(
            text("ALTER TABLE users ADD COLUMN IF NOT EXISTS locale VARCHAR(8) NOT NULL DEFAULT 'ru'")
        )
        connection.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS referral_code VARCHAR(16)"))
        connection.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS referred_by_user_id BIGINT"))
        connection.execute(
            text("ALTER TABLE users ADD COLUMN IF NOT EXISTS books_balance INTEGER NOT NULL DEFAULT 0")
        )
        connection.execute(
            text("ALTER TABLE users ADD COLUMN IF NOT EXISTS books_purchased INTEGER NOT NULL DEFAULT 0")
        )
        connection.execute(
            text("ALTER TABLE users ADD COLUMN IF NOT EXISTS amount_paid_minor INTEGER NOT NULL DEFAULT 0")
        )
        connection.execute(
            text("ALTER TABLE users ADD COLUMN IF NOT EXISTS support_pending BOOLEAN NOT NULL DEFAULT false")
        )
        connection.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS bot_menu_message_id BIGINT"))
        connection.execute(
            text("ALTER TABLE users ADD COLUMN IF NOT EXISTS ideas_enabled BOOLEAN NOT NULL DEFAULT false")
        )
        connection.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS ideas_date DATE"))
        connection.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS ideas_interval_days INTEGER"))
        connection.execute(
            text("ALTER TABLE users ADD COLUMN IF NOT EXISTS gift_available BOOLEAN NOT NULL DEFAULT false")
        )
        connection.execute(text("UPDATE users SET ideas_enabled = false WHERE ideas_enabled AND ideas_date IS NULL"))
        missing = connection.execute(text("SELECT telegram_user_id FROM users WHERE referral_code IS NULL")).fetchall()
        for (user_id,) in missing:
            connection.execute(
                text("UPDATE users SET referral_code = :code WHERE telegram_user_id = :id"),
                {"code": secrets.token_hex(4), "id": user_id},
            )
        connection.execute(text("ALTER TABLE users ALTER COLUMN referral_code SET NOT NULL"))
        connection.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_users_referral_code ON users (referral_code)"))
        connection.execute(
            text(
                """
                DO $$ BEGIN
                  ALTER TABLE users
                    ADD CONSTRAINT fk_users_referred_by
                    FOREIGN KEY (referred_by_user_id) REFERENCES users (telegram_user_id);
                EXCEPTION
                  WHEN duplicate_object THEN NULL;
                END $$;
                """
            )
        )
    if "orders" in tables:
        connection.execute(
            text(
                """
                UPDATE orders
                SET delivery_status = 'sent'
                WHERE status = 'done' AND delivery_status IS NULL
                """
            )
        )
        connection.execute(text("UPDATE orders SET delivery_status = 'pending' WHERE delivery_status IS NULL"))
        connection.execute(text("ALTER TABLE orders ALTER COLUMN delivery_status SET DEFAULT 'pending'"))
        connection.execute(text("ALTER TABLE orders ALTER COLUMN delivery_status SET NOT NULL"))
    if "client_threads" in tables:
        connection.execute(
            text(
                "ALTER TABLE client_threads ADD COLUMN IF NOT EXISTS reported_problem BOOLEAN NOT NULL DEFAULT false"
            )
        )
        connection.execute(
            text(
                "ALTER TABLE client_threads ADD COLUMN IF NOT EXISTS sent_suggestion BOOLEAN NOT NULL DEFAULT false"
            )
        )
        connection.execute(text("ALTER TABLE client_threads ADD COLUMN IF NOT EXISTS topic_mark VARCHAR(16)"))
    if "payments" in tables:
        apply_pilot_schema(connection)


def apply_pilot_schema(connection: Connection) -> None:
    tables = _tables(connection)
    for table, columns in PILOT_COLUMNS.items():
        if table not in tables:
            continue
        for column in columns:
            connection.execute(text(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {column}"))


def ensure_client_messages(connection: Connection) -> None:
    if "client_messages" in _tables(connection):
        return
    connection.execute(
        text(
            """
            CREATE TABLE client_messages (
                id UUID PRIMARY KEY,
                telegram_user_id BIGINT NOT NULL,
                text TEXT NOT NULL
            )
            """
        )
    )
    connection.execute(text("CREATE INDEX IF NOT EXISTS ix_client_messages_telegram_user_id ON client_messages (telegram_user_id)"))


def ensure_current_schema(connection: Connection) -> None:
    apply_legacy_columns(connection)
    apply_pilot_schema(connection)
    ensure_client_messages(connection)
