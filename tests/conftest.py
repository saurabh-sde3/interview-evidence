from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from interview_evidence.config import Settings
from interview_evidence.main import create_app


@pytest.fixture
def settings() -> Settings:
    # _env_file=None keeps a developer's own .env out of the test run.
    return Settings(_env_file=None, environment="test")


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as test_client:
        yield test_client
