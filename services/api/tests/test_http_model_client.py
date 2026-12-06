import httpx
import pytest

from journal_api.model_client.base import ModelUnavailableError
from journal_api.model_client.http import HttpModelClient


def test_version_reads_from_info() -> None:
    seen: list[str] = []

    def answer(request: httpx.Request) -> httpx.Response:
        seen.append(request.method)
        seen.append(request.url.path)
        return httpx.Response(200, json={"version": "test-model@7"})

    client = HttpModelClient("http://model.test", transport=httpx.MockTransport(answer))

    assert client.version() == "test-model@7"
    assert seen == ["GET", "/info"]


def test_version_raises_model_unavailable_on_an_error_status() -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    client = HttpModelClient("http://model.test", transport=httpx.MockTransport(answer))

    with pytest.raises(ModelUnavailableError) as raised:
        client.version()

    assert isinstance(raised.value.__cause__, httpx.HTTPStatusError)


@pytest.mark.parametrize(
    "network_error",
    [httpx.ConnectError, httpx.ConnectTimeout, httpx.ReadTimeout],
    ids=["connection refused", "connect timeout", "read timeout"],
)
def test_version_raises_model_unavailable_on_a_network_error(
    network_error: type[httpx.TransportError],
) -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        raise network_error("network failure", request=request)

    client = HttpModelClient("http://model.test", transport=httpx.MockTransport(answer))

    with pytest.raises(ModelUnavailableError) as raised:
        client.version()

    assert isinstance(raised.value.__cause__, network_error)


def test_version_uses_a_shorter_timeout_than_embed() -> None:
    timeouts: dict[str, float] = {}

    def answer(request: httpx.Request) -> httpx.Response:
        timeouts[request.url.path] = request.extensions["timeout"]["read"]
        return httpx.Response(
            200,
            json={"version": "test-model@7", "model_version": "v", "embeddings": []},
        )

    client = HttpModelClient(
        "http://model.test", timeout=10.0, transport=httpx.MockTransport(answer)
    )
    client.version()
    client.embed(["anything"])

    assert timeouts == {"/info": 2.0, "/embed": 10.0}


@pytest.mark.parametrize(
    ("timeout", "expected_connect"),
    [(10.0, 2.0), (1.0, 1.0)],
    ids=["connect is capped at 2 s", "connect never exceeds the timeout"],
)
def test_embed_uses_a_separate_connect_timeout(
    timeout: float, expected_connect: float
) -> None:
    seen: dict[str, float] = {}

    def answer(request: httpx.Request) -> httpx.Response:
        seen.update(request.extensions["timeout"])
        return httpx.Response(200, json={"model_version": "v", "embeddings": []})

    client = HttpModelClient(
        "http://model.test", timeout=timeout, transport=httpx.MockTransport(answer)
    )
    client.embed(["anything"])

    assert seen == {
        "connect": expected_connect,
        "read": timeout,
        "write": timeout,
        "pool": timeout,
    }
