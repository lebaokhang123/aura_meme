from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from app.observability import LOGGER, ObservabilityMiddleware, metrics, request_id


def test_request_id_and_metrics_only_use_allowlisted_fields(monkeypatch, tmp_path):
    events = []
    monkeypatch.setattr(LOGGER, "log", lambda _level, event: events.append(event))
    token = "a" * 64
    secret_file = tmp_path / "scrape"
    secret_file.write_text(token, encoding="utf-8")
    monkeypatch.setenv("AURAMEME_METRICS_TOKEN_FILE", str(secret_file))

    app = FastAPI()
    app.add_middleware(ObservabilityMiddleware)
    app.add_api_route("/metrics", metrics, methods=["GET"])

    @app.get("/synthetic/{value}", status_code=503)
    def synthetic(value: str, request: Request):
        return {"request_id": request_id()}

    with TestClient(app) as client:
        response = client.get("/synthetic/sample-private?email=user%40example.invalid",
                              headers={"X-Request-ID": "untrusted-input"})
        assert response.status_code == 503
        assert response.json()["request_id"] == response.headers["X-Request-ID"]
        assert client.get("/metrics").status_code == 401
        report = client.get("/metrics", headers={"Authorization": f"Bearer {token}"})
        assert report.status_code == 200

    assert 'route="/synthetic/{value}"' in report.text and 'status_class="5xx"' in report.text
    assert response.headers["X-Request-ID"] in events[0]
    for raw in ("sample-private", "example.invalid", "untrusted-input", token):
        assert raw not in report.text
        assert all(raw not in event for event in events)


def test_metrics_fail_closed_when_unconfigured(monkeypatch):
    monkeypatch.delenv("AURAMEME_METRICS_TOKEN_FILE", raising=False)
    app = FastAPI()
    app.add_api_route("/metrics", metrics, methods=["GET"])
    with TestClient(app) as client:
        assert client.get("/metrics").status_code == 404
