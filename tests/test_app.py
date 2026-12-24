from fastapi.testclient import TestClient

from interview_evidence import __version__
from interview_evidence.config import Settings
from interview_evidence.main import create_app


def test_live_reports_status_and_version(client):
    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": __version__}


def test_docs_are_available_outside_production(client):
    assert client.get("/docs").status_code == 200


def test_docs_are_hidden_in_production():
    app = create_app(Settings(_env_file=None, environment="production"))

    with TestClient(app) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/openapi.json").status_code == 404
