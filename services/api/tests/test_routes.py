from fastapi.testclient import TestClient

from journal_api.deps import get_model_client
from journal_api.main import app
from journal_api.model_client.base import EmbedResult, ModelUnavailableError


class DownClient:
    def embed(self, texts: list[str]) -> EmbedResult:
        raise ModelUnavailableError("model service request failed")


def test_list_journals(client: TestClient) -> None:
    response = client.get("/v1/journals")

    assert response.status_code == 200
    assert len(response.json()["journals"]) == 20


def test_suggestions_ranks_the_matching_journal_first(client: TestClient) -> None:
    response = client.post(
        "/v1/suggestions",
        json={
            "title": "climate and atmosphere",
            "abstract": "weather and climate research",
        },
    )
    assert response.status_code == 200

    response_json = response.json()

    assert response_json["model_version"] == "fake-1"
    assert len(response_json["suggestions"]) == 5
    assert response_json["suggestions"][0]["journal"]["id"] == "climate-and-atmosphere"
    scores = [suggestion["score"] for suggestion in response_json["suggestions"]]
    assert scores == sorted(scores, reverse=True)


def test_suggestions_missing_abstract(client: TestClient) -> None:
    response = client.post(
        "/v1/suggestions",
        json={
            "title": "oncology research",
        },
    )
    assert response.status_code == 422


def test_suggestions_whitespace_title(client: TestClient) -> None:
    response = client.post(
        "/v1/suggestions",
        json={
            "title": "     ",
            "abstract": "a research on cancer and tumors",
        },
    )
    assert response.status_code == 422


def test_suggestions_returns_503_when_the_model_is_down(client: TestClient) -> None:
    app.dependency_overrides[get_model_client] = lambda: DownClient()
    response = client.post(
        "/v1/suggestions",
        json={
            "title": "climate and atmosphere",
            "abstract": "weather and climate research",
        },
    )
    assert response.status_code == 503
