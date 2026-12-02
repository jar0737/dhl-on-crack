from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config


@pytest.fixture(scope="session", autouse=True)
def migrated_database():
    """Bring the test database to the latest schema, exactly as a deployment would."""
    command.upgrade(Config(str(Path(__file__).resolve().parents[1] / "alembic.ini")), "head")
