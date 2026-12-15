"""The API key: who gets in, and the settings that refuse to run open."""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import Settings, settings

GRAPH_INFO = "/api/v1/routes/graph-info"


@pytest.fixture
def with_key(monkeypatch):
    monkeypatch.setattr(settings, "api_key", "s3cret")


def _settings(monkeypatch, **values) -> Settings:
    """Settings from these values only, not from the shell or a local .env."""
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.delenv("API_KEY", raising=False)
    return Settings(_env_file=None, **values)


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"X-API-Key": ""},
        {"X-API-Key": "nope"},
        {"X-API-Key": "s3cretx"},
        {"X-API-Key": "clé".encode()},
    ],
)
def test_a_missing_or_wrong_key_is_refused(client, with_key, headers):
    response = client.get(GRAPH_INFO, headers=headers)
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid or missing API key"}


def test_the_right_key_gets_in(client, with_key):
    assert client.get(GRAPH_INFO, headers={"X-API-Key": "s3cret"}).status_code == 200


def test_the_key_is_not_read_from_the_url(client, with_key):
    assert client.get(f"{GRAPH_INFO}?apikey=s3cret&api_key=s3cret").status_code == 401


@pytest.mark.parametrize("api_key", ["", "  "])
def test_production_refuses_to_start_without_a_key(monkeypatch, api_key):
    with pytest.raises(ValidationError, match="API_KEY is empty"):
        _settings(monkeypatch, environment="production", api_key=api_key)


def test_production_is_the_default(monkeypatch):
    with pytest.raises(ValidationError, match="API_KEY is empty"):
        _settings(monkeypatch)


def test_development_runs_without_a_key(monkeypatch):
    assert _settings(monkeypatch, environment="development").api_key == ""


def test_the_raw_data_files_are_not_served(client):
    assert client.get("/data/lausanne.graphml").status_code == 404


def _run_app(code: str, **env) -> subprocess.CompletedProcess:
    """Import the app in a new process: what it exposes is decided at import."""
    clean = {k: v for k, v in os.environ.items() if k not in ("ENVIRONMENT", "API_KEY")}
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=Path(__file__).parent.parent,
        env={**clean, **env},
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_the_app_does_not_start_open_in_production():
    result = _run_app("import app.main")
    assert result.returncode != 0
    assert "API_KEY is empty" in result.stderr


def test_the_docs_are_off_in_production():
    code = (
        "from fastapi.testclient import TestClient\n"
        "from app.main import app\n"
        "client = TestClient(app)\n"
        "paths = ['/docs', '/redoc', '/openapi.json', '/health']\n"
        "print([client.get(p).status_code for p in paths])\n"
    )
    result = _run_app(code, ENVIRONMENT="production", API_KEY="s3cret")
    assert result.stdout.strip().endswith("[404, 404, 404, 200]"), result.stderr


def test_the_docs_are_there_in_development(client):
    assert client.get("/docs").status_code == 200
