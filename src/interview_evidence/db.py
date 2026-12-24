from sqlalchemy import Engine, create_engine

from interview_evidence.config import Settings


def build_engine(settings: Settings) -> Engine:
    return create_engine(
        settings.database_url.get_secret_value(),
        # Test pooled connections before use, so a database restart doesn't fail the next request.
        pool_pre_ping=True,
        connect_args={"connect_timeout": 3},
    )
