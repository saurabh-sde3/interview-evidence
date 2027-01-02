from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, make_url, text
from sqlalchemy.orm import Session

from interview_evidence.api.deps import get_session
from interview_evidence.config import Settings
from interview_evidence.db import build_engine
from interview_evidence.main import create_app

ALEMBIC_INI = Path(__file__).parent.parent / "alembic.ini"


@pytest.fixture(scope="session")
def settings() -> Settings:
    # _env_file=None keeps a developer's own .env out of the test run.
    base = Settings(_env_file=None, environment="test")
    url = make_url(base.database_url.get_secret_value())
    test_url = url.set(database=f"{url.database}_test")
    return Settings(
        _env_file=None,
        environment="test",
        database_url=test_url.render_as_string(hide_password=False),
    )


@pytest.fixture(scope="session")
def engine(settings: Settings) -> Iterator[Engine]:
    """An empty test database, recreated for every test run."""
    name = make_url(settings.database_url.get_secret_value()).database
    admin = build_engine(Settings(_env_file=None, environment="test"))
    with admin.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        connection.execute(text(f'CREATE DATABASE "{name}"'))
    admin.dispose()

    engine = build_engine(settings)
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    return Config(ALEMBIC_INI)


@pytest.fixture(scope="session")
def migrated_engine(engine: Engine, alembic_config: Config) -> Engine:
    # Tests use the real migrations instead of create_all, so a broken migration fails here.
    with engine.connect() as connection:
        alembic_config.attributes["connection"] = connection
        command.upgrade(alembic_config, "head")
        connection.commit()
    return engine


@pytest.fixture
def connection(migrated_engine: Engine) -> Iterator[Connection]:
    """A connection whose changes are always rolled back, even if the test commits."""
    with migrated_engine.connect() as connection:
        transaction = connection.begin()
        yield connection
        transaction.rollback()


@pytest.fixture
def session(connection: Connection) -> Iterator[Session]:
    with Session(connection, join_transaction_mode="create_savepoint") as session:
        yield session


@pytest.fixture
def client(settings: Settings, migrated_engine: Engine) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture
def api(settings: Settings, connection: Connection) -> Iterator[TestClient]:
    """A client whose requests each get their own session, as in production, but leave no data."""

    def rolled_back_session() -> Iterator[Session]:
        with Session(connection, join_transaction_mode="create_savepoint") as session:
            yield session

    app = create_app(settings)
    app.dependency_overrides[get_session] = rolled_back_session
    with TestClient(app) as test_client:
        yield test_client
