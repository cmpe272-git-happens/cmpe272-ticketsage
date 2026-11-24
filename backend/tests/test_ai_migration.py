"""Migration 0005 creates an ai_suggestions table that matches app.models.ai exactly.

Uses a throwaway database (see test_kb_migration.py). Skipped if Postgres isn't reachable.
"""

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect

from app.db import Base
from app.models.ai import AISuggestionRecord
from tests.test_kb_migration import _alembic_config, scratch_db_url  # noqa: F401 (fixture)

TABLE = AISuggestionRecord.__tablename__


def _differences(url: str) -> list:
    scratch = create_engine(url)
    try:
        with scratch.connect() as conn:
            context = MigrationContext.configure(
                conn,
                opts={
                    "include_object": lambda obj, name, type_, reflected, compare_to: (
                        type_ != "table" or name == TABLE
                    ),
                    "compare_server_default": True,
                },
            )
            return compare_metadata(context, Base.metadata)
    finally:
        scratch.dispose()


def _has_table(url: str) -> bool:
    scratch = create_engine(url)
    try:
        return TABLE in inspect(scratch).get_table_names()
    finally:
        scratch.dispose()


def test_migration_creates_ai_suggestions_matching_the_model(scratch_db_url: str) -> None:  # noqa: F811
    command.upgrade(_alembic_config(), "head")

    assert _has_table(scratch_db_url)
    assert _differences(scratch_db_url) == []


def test_ai_suggestions_migration_downgrades_and_upgrades(scratch_db_url: str) -> None:  # noqa: F811
    config = _alembic_config()
    command.upgrade(config, "head")

    command.downgrade(config, "0004_kb_tables")
    assert not _has_table(scratch_db_url)

    command.upgrade(config, "head")
    assert _differences(scratch_db_url) == []
