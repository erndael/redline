import fakeredis
import pytest
from fastapi.testclient import TestClient

from journal_api.analysis_store import RedisAnalysisStore
from journal_api.deps import get_analysis_store, get_model_client
from journal_api.main import app
from journal_api.model_client.base import EmbedResult, ModelUnavailableError

SERVICE_UNAVAILABLE_BODY = {
    "code": "service_unavailable",
    "message": "service temporarily unavailable",
    "details": [],
}


class DownModelClient:
    def embed(self, texts: list[str]) -> EmbedResult:
        raise ModelUnavailableError("model is down")

    def version(self) -> str:
        raise ModelUnavailableError("model is down")


def test_health_returns_ok(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_returns_ok_when_redis_and_the_model_are_down(
    client: TestClient, redis_server: fakeredis.FakeServer
) -> None:
    redis_server.connected = False
    app.dependency_overrides[get_model_client] = lambda: DownModelClient()

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_returns_the_model_version(client: TestClient) -> None:
    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "model_version": "fake-1"}


def test_ready_returns_503_when_redis_is_down(
    client: TestClient,
    redis_server: fakeredis.FakeServer,
    caplog: pytest.LogCaptureFixture,
) -> None:
    redis_server.connected = False

    response = client.get("/ready")

    assert response.status_code == 503
    assert response.json() == SERVICE_UNAVAILABLE_BODY
    assert "GET /ready: analysis store unavailable" in caplog.text


def test_ready_returns_503_when_the_model_is_down(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    app.dependency_overrides[get_model_client] = lambda: DownModelClient()

    response = client.get("/ready")

    assert response.status_code == 503
    assert response.json() == SERVICE_UNAVAILABLE_BODY
    assert "GET /ready: model is down" in caplog.text


def test_ready_uses_the_model_client_opened_at_startup(
    store: RedisAnalysisStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("JOURNAL_API_MODEL_CLIENT", "fake")
    monkeypatch.setitem(app.dependency_overrides, get_analysis_store, lambda: store)

    with TestClient(app) as test_client:
        response = test_client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "model_version": "fake-1"}


def test_openapi_documents_health_and_ready() -> None:
    spec = app.openapi()
    health = spec["paths"]["/health"]["get"]["responses"]
    ready = spec["paths"]["/ready"]["get"]["responses"]
    schemas = spec["components"]["schemas"]
    error_schema = {"$ref": "#/components/schemas/ErrorResponse"}

    assert set(health) == {"200"}
    assert set(ready) == {"200", "503"}
    assert ready["503"]["content"]["application/json"]["schema"] == error_schema
    assert schemas["HealthResponse"]["required"] == ["status"]
    assert schemas["ReadyResponse"]["required"] == ["status", "model_version"]
