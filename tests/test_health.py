from fastapi.testclient import TestClient

from interview_evidence import __version__
from interview_evidence.config import Settings
from interview_evidence.main import create_app

UNREACHABLE = "postgresql+psycopg://someone:hidden-password@127.0.0.1:1/nothing"


def test_live_reports_status_and_version(client):
    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": __version__}


def test_ready_when_database_answers(client):
    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_database_outage_fails_readiness_but_not_liveness():
    settings = Settings(_env_file=None, environment="test", database_url=UNREACHABLE)

    with TestClient(create_app(settings)) as client:
        ready = client.get("/health/ready")
        live = client.get("/health/live")

    assert ready.status_code == 503
    assert ready.json() == {"detail": "database unavailable"}
    assert live.status_code == 200


def test_settings_do_not_print_the_database_password():
    settings = Settings(_env_file=None, database_url=UNREACHABLE)

    assert "hidden-password" not in repr(settings)
