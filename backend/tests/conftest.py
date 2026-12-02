"""Tests run against a separate database (<your database>_test) so they never touch dev data.

It is created if missing and migrated to the latest Alembic revision before any test runs.
Override with TEST_DATABASE_URL.
"""

import os
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.core.config import settings

_dev_url = make_url(settings.database_url)
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL") or _dev_url.set(
    database=f"{_dev_url.database}_test"
).render_as_string(hide_password=False)

# Must happen before app.core.database (which builds the engine) is imported by any test module.
settings.database_url = TEST_DATABASE_URL


def _ensure_database_exists(url: str) -> None:
    target = make_url(url)
    server = create_engine(target.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with server.connect() as conn:
        exists = conn.scalar(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": target.database})
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{target.database}"'))
    server.dispose()


def pytest_sessionstart(session):
    from alembic import command
    from alembic.config import Config

    _ensure_database_exists(TEST_DATABASE_URL)
    command.upgrade(Config(str(Path(__file__).resolve().parents[1] / "alembic.ini")), "head")
