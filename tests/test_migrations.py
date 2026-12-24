from alembic import command
from sqlalchemy import inspect


def test_models_match_migrations(migrated_engine, alembic_config):
    with migrated_engine.connect() as connection:
        alembic_config.attributes["connection"] = connection
        command.check(alembic_config)


def test_migrations_can_be_undone_and_reapplied(migrated_engine, alembic_config):
    # Postgres can roll back table changes, so the shared test database ends up unchanged.
    with migrated_engine.connect() as connection, connection.begin() as transaction:
        alembic_config.attributes["connection"] = connection
        command.downgrade(alembic_config, "base")
        assert inspect(connection).get_table_names() == ["alembic_version"]
        command.upgrade(alembic_config, "head")
        transaction.rollback()
