"""The generic 500 body and the optional API key."""

import pytest

from app.config import settings
from app.services.area_graph import AreaGraph

SECRET = "db password is hunter2"

# Every endpoint that runs the model, and what to break under it.
BROKEN = [
    ("GET", "/api/v1/routes/graph-info", None, "graph_info"),
    (
        "POST",
        "/api/v1/routes/calculate",
        {"pairs": [{"origin": 1000, "destination": 1001}]},
        "calculate_routes",
    ),
    (
        "POST",
        "/api/v1/routes/recalculate",
        {"edge_modifications": []},
        "recalculate_with_modifications",
    ),
    ("GET", "/api/v1/routes/baseline", None, "baseline_payload"),
    (
        "POST",
        "/api/v1/routes/random-pairs",
        {"count": 5, "sampling_method": "simple"},
        "generate_random_pairs",
    ),
]


def test_unhandled_errors_do_not_leak_internals(client):
    response = client.get("/_test/boom")
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    assert "hunter2" not in response.text
    assert "Traceback" not in response.text


def _assert_generic_500(response):
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}


@pytest.mark.parametrize("method, url, body, broken", BROKEN)
def test_no_endpoint_gives_the_exception_text(client, monkeypatch, method, url, body, broken):
    def boom(*args, **kwargs):
        raise RuntimeError(SECRET)

    monkeypatch.setattr(AreaGraph, broken, boom)
    _assert_generic_500(client.request(method, url, json=body))


def test_clear_cache_and_habitat_do_not_leak_either(client, graph_service, monkeypatch):
    from app.api.v1 import routes

    def boom(*args, **kwargs):
        raise RuntimeError(SECRET)

    monkeypatch.setattr(graph_service, "clear_route_cache", boom)
    _assert_generic_500(client.post("/api/v1/routes/clear-cache"))
    monkeypatch.setattr(routes, "_cached_json", boom)
    _assert_generic_500(client.get("/api/v1/routes/habitat-geojson"))


@pytest.mark.parametrize("error", [ValueError, RuntimeError])
def test_the_waste_solver_does_not_leak_either(client, cvrp_service, monkeypatch, error):
    """These two types used to be sent back as a 422 and a 503."""

    async def boom(request):
        raise error(SECRET)

    monkeypatch.setattr(cvrp_service, "solve", boom)
    _assert_generic_500(client.post("/api/v1/cvrp/solve", json={"waste_type": "DI"}))


def test_the_root_does_not_give_the_version(client):
    assert client.get("/").json() == {"status": "ok", "service": "BlueCity Traffic Analysis API"}


def test_api_is_open_when_no_key_is_set(client):
    assert settings.api_key == ""
    assert client.get("/api/v1/routes/graph-info").status_code == 200


def test_api_key_is_required_once_it_is_set(client, monkeypatch):
    monkeypatch.setattr(settings, "api_key", "s3cret")

    assert client.get("/api/v1/routes/graph-info").status_code == 401
    assert client.get("/api/v1/cvrp/centroids?waste_type=DI").status_code == 401
    assert client.get("/api/v1/routes/graph-info", headers={"X-API-Key": "nope"}).status_code == 401

    ok = client.get("/api/v1/routes/graph-info", headers={"X-API-Key": "s3cret"})
    assert ok.status_code == 200


def test_health_stays_open_with_a_key_set(client, monkeypatch):
    monkeypatch.setattr(settings, "api_key", "s3cret")
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200
