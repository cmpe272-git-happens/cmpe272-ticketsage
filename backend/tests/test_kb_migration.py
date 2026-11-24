"""The Alembic migrations create KB tables that match app.models.kb exactly.

Runs every migration on a throwaway database, compares the KB tables with the models,
then checks that downgrade and upgrade both work. Skipped if Postgres isn't reachable.
"""

import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError

from app.db import Base, engine
from app.models.kb import KBChunk, KBDocument

KB_TABLES = {KBDocument.__tablename__, KBChunk.__tablename__}
MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / "migrations"


@pytest.fixture
def scratch_db_url(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """Create an empty database for the test and drop it afterwards."""
    name = f"ticketsage_migration_{uuid.uuid4().hex[:8]}"
    admin = engine.execution_options(isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as conn:
            conn.execute(text(f'CREATE DATABASE "{name}"'))
    except OperationalError:
        pytest.skip("Postgres not reachable; start it with docker compose")

    url = make_url(engine.url).set(database=name).render_as_string(hide_password=False)
    # migrations/env.py reads the database URL from the settings.
    monkeypatch.setenv("DATABASE_URL", url)
    from app.config import get_settings

    get_settings.cache_clear()
    try:
        yield url
    finally:
        get_settings.cache_clear()
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))


def _alembic_config() -> Config:
    # Built in code, not from alembic.ini: loading its logging setup would reset pytest's
    # log capture for the tests that run after this one.
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    return config


def _kb_differences(url: str) -> list:
    """Differences between the migrated KB tables and the models (empty if they match)."""
    scratch = create_engine(url)
    try:
        with scratch.connect() as conn:
            context = MigrationContext.configure(
                conn,
                # Only compare the KB tables (in the models and in the database).
                opts={
                    "include_object": lambda obj, name, type_, reflected, compare_to: (
                        type_ != "table" or name in KB_TABLES
                    )
                },
            )
            return compare_metadata(context, Base.metadata)
    finally:
        scratch.dispose()


def _tables(url: str) -> set[str]:
    scratch = create_engine(url)
    try:
        return set(inspect(scratch).get_table_names())
    finally:
        scratch.dispose()


def test_migrations_create_kb_tables_matching_the_models(scratch_db_url: str) -> None:
    command.upgrade(_alembic_config(), "head")

    assert KB_TABLES <= _tables(scratch_db_url)
    assert _kb_differences(scratch_db_url) == []


def test_kb_migration_downgrades_and_upgrades_again(scratch_db_url: str) -> None:
    config = _alembic_config()
    command.upgrade(config, "head")

    command.downgrade(config, "0003_sla_flags")
    assert not KB_TABLES & _tables(scratch_db_url)

    command.upgrade(config, "head")
    assert _kb_differences(scratch_db_url) == []


def test_kb_migration_replaces_tables_made_without_alembic(scratch_db_url: str) -> None:
    """A database whose KB tables came from the old --create-tables option still upgrades."""
    config = _alembic_config()
    command.upgrade(config, "0003_sla_flags")
    scratch = create_engine(scratch_db_url)
    try:
        with scratch.begin() as conn:
            # An old-style table, missing columns that were added later.
            conn.execute(text("CREATE TABLE kb_documents (id serial PRIMARY KEY, title text)"))
    finally:
        scratch.dispose()

    command.upgrade(config, "head")
    assert _kb_differences(scratch_db_url) == []
