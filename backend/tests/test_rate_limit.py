"""The calls per minute on the endpoints that cost CPU."""

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.rate_limit import SlidingWindow

# An empty body is enough for the POST: the limit runs before the body check,
# so a call that goes through answers 422 and costs nothing.
LIMITED = [
    ("rate_limit_areas", "POST", "/api/v1/areas"),
    ("rate_limit_recalculate", "POST", "/api/v1/routes/recalculate"),
    ("rate_limit_baseline", "GET", "/api/v1/routes/baseline?od_pairs=0"),
    ("rate_limit_cvrp_solve", "POST", "/api/v1/cvrp/solve"),
]


class Clock:
    now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_the_window_slides():
    clock = Clock()
    window = SlidingWindow(window_s=60, clock=clock)
    key = ("areas", "1.2.3.4")

    assert window.hit(key, 2) is None
    clock.now += 40
    assert window.hit(key, 2) is None
    assert window.hit(key, 2) == pytest.approx(20)
    # the first call is out of the window, the second is still in
    clock.now += 20
    assert window.hit(key, 2) is None
    assert window.hit(key, 2) == pytest.approx(40)


def test_a_refused_call_does_not_count():
    clock = Clock()
    window = SlidingWindow(window_s=60, clock=clock)
    key = ("areas", "1.2.3.4")
    window.hit(key, 1)
    for _ in range(10):
        clock.now += 5
        window.hit(key, 1)
    clock.now += 10
    assert window.hit(key, 1) is None


def test_the_clients_that_left_are_forgotten():
    clock = Clock()
    window = SlidingWindow(window_s=60, clock=clock)
    for i in range(100):
        window.hit(("areas", f"10.0.0.{i}"), 5)
    clock.now += 61
    window.hit(("areas", "1.2.3.4"), 5)
    assert list(window._calls) == [("areas", "1.2.3.4")]


@pytest.mark.parametrize("setting, method, url", LIMITED)
def test_over_the_limit_is_a_429(client, monkeypatch, setting, method, url):
    monkeypatch.setattr(settings, setting, 2)
    for _ in range(2):
        assert client.request(method, url).status_code == 422

    response = client.request(method, url)
    assert response.status_code == 429
    assert response.json()["detail"]["code"] == "rate_limited"
    assert 1 <= int(response.headers["Retry-After"]) <= 60


def test_every_client_and_every_endpoint_has_its_own_count(client, monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_areas", 1)
    client.post("/api/v1/areas")
    assert client.post("/api/v1/areas").status_code == 429

    assert client.post("/api/v1/routes/recalculate").status_code == 422
    neighbour = TestClient(client.app, client=("10.0.0.2", 50000))
    assert neighbour.post("/api/v1/areas").status_code == 422


def test_zero_turns_the_limit_off(client, monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_areas", 0)
    assert {client.post("/api/v1/areas").status_code for _ in range(50)} == {422}


def test_the_cheap_endpoints_have_no_limit(client, monkeypatch):
    for setting, _, _ in LIMITED:
        monkeypatch.setattr(settings, setting, 1)
    calls = [client.get("/api/v1/routes/graph-info").status_code for _ in range(10)]
    assert calls == [200] * 10


def test_a_call_without_the_key_does_not_use_the_limit(client, monkeypatch):
    monkeypatch.setattr(settings, "api_key", "s3cret")
    monkeypatch.setattr(settings, "rate_limit_areas", 1)
    for _ in range(3):
        assert client.post("/api/v1/areas").status_code == 401
    assert client.post("/api/v1/areas", headers={"X-API-Key": "s3cret"}).status_code == 422
