"""Единственный путь схемы: Alembic. Старые базы без alembic_version штампуем на 011."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text

from app.config import get_settings
from app.db import sync_engine

BACKEND_DIR = Path(__file__).resolve().parents[1]


def alembic_config() -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", get_settings().database_url_sync)
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    return config


def current_revision() -> str | None:
    inspector = inspect(sync_engine)
    if "alembic_version" not in inspector.get_table_names():
        return None
    with sync_engine.connect() as connection:
        return connection.execute(text("SELECT version_num FROM alembic_version")).scalar()


def upgrade_schema() -> None:
    inspector = inspect(sync_engine)
    tables = set(inspector.get_table_names())
    config = alembic_config()
    if current_revision() is None and tables.intersection({"users", "orders"}):
        command.stamp(config, "011")
    command.upgrade(config, "head")


def main() -> None:
    upgrade_schema()


if __name__ == "__main__":
    main()
