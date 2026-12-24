import pytest
from pydantic import ValidationError

from interview_evidence.config import Settings


def test_reads_prefixed_environment_variables(monkeypatch):
    monkeypatch.setenv("IE_ENVIRONMENT", "production")
    monkeypatch.setenv("IE_LOG_LEVEL", "WARNING")

    settings = Settings(_env_file=None)

    assert settings.environment == "production"
    assert settings.log_level == "WARNING"


def test_rejects_unknown_environment(monkeypatch):
    monkeypatch.setenv("IE_ENVIRONMENT", "staging-typo")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)
