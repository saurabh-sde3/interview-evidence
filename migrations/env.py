from alembic import context

from interview_evidence import models  # noqa: F401  (registers the tables on Base.metadata)
from interview_evidence.config import get_settings
from interview_evidence.db import Base, build_engine


def run_migrations() -> None:
    # Tests pass their own connection, so migrations run against the test database.
    connection = context.config.attributes.get("connection")
    if connection is not None:
        run_with(connection)
        return

    engine = build_engine(get_settings())
    with engine.connect() as connection:
        run_with(connection)
    engine.dispose()


def run_with(connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    raise SystemExit("Offline mode is not supported. Run migrations against a database.")

run_migrations()
