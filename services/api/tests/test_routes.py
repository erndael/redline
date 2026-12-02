from fastapi.testclient import TestClient


def test_list_journals(client: TestClient) -> None:
    response = client.get("/v1/journals")

    assert response.status_code == 200
    assert len(response.json()["journals"]) == 20
