import fakeredis
import pytest
from fastapi.testclient import TestClient

from journal_api.analysis_store import RedisAnalysisStore
from journal_api.main import app
from journal_api.model_client.fake import FakeModelClient
from journal_api.processing import process_analysis
from journal_api.schemas import (
    AnalysisStatus,
    Journal,
    Manuscript,
    SuggestionsResponse,
)

MANUSCRIPT_BODY = {
    "title": "climate and atmosphere",
    "abstract": "weather and climate research",
}


@pytest.fixture
def manuscript() -> Manuscript:
    return Manuscript(**MANUSCRIPT_BODY)


def test_create_returns_202_with_a_pending_analysis(client: TestClient) -> None:
    response = client.post("/v1/analyses", json=MANUSCRIPT_BODY)

    assert response.status_code == 202
    body = response.json()
    assert body["id"]
    assert body == {
        "id": body["id"],
        "status": "pending",
        "result": None,
        "error": None,
    }


def test_create_stores_the_manuscript(
    client: TestClient, store: RedisAnalysisStore, manuscript: Manuscript
) -> None:
    response = client.post("/v1/analyses", json=MANUSCRIPT_BODY)

    stored = store.get(response.json()["id"])
    assert stored is not None
    assert stored.status == AnalysisStatus.PENDING
    assert stored.manuscript == manuscript


def test_create_enqueues_the_new_analysis(
    client: TestClient, enqueued: list[str]
) -> None:
    response = client.post("/v1/analyses", json=MANUSCRIPT_BODY)

    assert enqueued == [response.json()["id"]]


@pytest.mark.parametrize(
    "body",
    [
        {"title": "oncology research"},
        {"abstract": "a study of tumours"},
        {"title": "     ", "abstract": "a study of tumours"},
        {"title": "oncology research", "abstract": ""},
        {"title": "x" * 301, "abstract": "a study of tumours"},
    ],
    ids=[
        "missing abstract",
        "missing title",
        "blank title",
        "empty abstract",
        "title too long",
    ],
)
def test_create_rejects_an_invalid_body(
    client: TestClient,
    redis_client: fakeredis.FakeRedis,
    enqueued: list[str],
    body: dict[str, str],
) -> None:
    response = client.post("/v1/analyses", json=body)

    assert response.status_code == 422
    assert enqueued == []
    assert redis_client.dbsize() == 0


def test_get_returns_a_pending_analysis(
    client: TestClient, store: RedisAnalysisStore, manuscript: Manuscript
) -> None:
    analysis = store.create(manuscript)

    response = client.get(f"/v1/analyses/{analysis.id}")

    assert response.status_code == 200
    assert response.json() == {
        "id": analysis.id,
        "status": "pending",
        "result": None,
        "error": None,
    }


def test_get_returns_the_result_when_done(
    client: TestClient,
    store: RedisAnalysisStore,
    manuscript: Manuscript,
    suggestions: SuggestionsResponse,
) -> None:
    analysis = store.create(manuscript)
    store.mark_done(analysis.id, suggestions)

    response = client.get(f"/v1/analyses/{analysis.id}")

    assert response.status_code == 200
    assert response.json() == {
        "id": analysis.id,
        "status": "done",
        "result": suggestions.model_dump(mode="json"),
        "error": None,
    }


def test_get_returns_the_error_when_failed(
    client: TestClient, store: RedisAnalysisStore, manuscript: Manuscript
) -> None:
    analysis = store.create(manuscript)
    store.mark_failed(analysis.id, "model service unavailable")

    response = client.get(f"/v1/analyses/{analysis.id}")

    # The request itself succeeded; the failure is reported in the body.
    assert response.status_code == 200
    assert response.json() == {
        "id": analysis.id,
        "status": "failed",
        "result": None,
        "error": "model service unavailable",
    }


def test_get_unknown_id_returns_404(client: TestClient) -> None:
    response = client.get("/v1/analyses/unknown-id")

    assert response.status_code == 404
    assert response.json() == {
        "code": "analysis_not_found",
        "message": "analysis not found",
        "details": [],
    }


def test_analysis_goes_from_pending_to_done(
    client: TestClient,
    store: RedisAnalysisStore,
    enqueued: list[str],
    journals: list[Journal],
) -> None:
    created = client.post("/v1/analyses", json=MANUSCRIPT_BODY).json()
    status_url = f"/v1/analyses/{created['id']}"

    assert client.get(status_url).json()["status"] == "pending"

    # Play the worker: take the id from the queue, as Celery will in step 3d.
    process_analysis(enqueued[0], store, FakeModelClient(), journals, top_k=3)

    body = client.get(status_url).json()
    assert body["status"] == "done"
    assert body["error"] is None
    assert body["result"]["model_version"] == "fake-1"
    assert len(body["result"]["suggestions"]) == 3
    assert body["result"]["suggestions"][0]["journal"]["id"] == "climate-and-atmosphere"


def test_openapi_documents_the_analysis_routes() -> None:
    spec = app.openapi()

    create = spec["paths"]["/v1/analyses"]["post"]
    assert "202" in create["responses"]
    assert "200" not in create["responses"]

    public_fields = spec["components"]["schemas"]["AnalysisResponse"]["properties"]
    assert set(public_fields) == {"id", "status", "result", "error"}
