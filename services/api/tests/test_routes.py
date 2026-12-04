import fakeredis
from fastapi.testclient import TestClient


def test_list_journals(client: TestClient) -> None:
    response = client.get("/v1/journals")

    assert response.status_code == 200
    assert len(response.json()["journals"]) == 20


def test_list_journals_works_when_the_store_is_down(
    client: TestClient, redis_server: fakeredis.FakeServer
) -> None:
    redis_server.connected = False

    response = client.get("/v1/journals")

    assert response.status_code == 200
    assert len(response.json()["journals"]) == 20
