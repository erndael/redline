import json
import logging

import fakeredis
import pytest
import redis

from journal_api.model_client.base import EmbedResult, ModelUnavailableError
from journal_api.model_client.caching import CachingModelClient, embedding_key
from journal_api.model_client.fake import FakeModelClient

TTL_SECONDS = 300


class RecordingClient:
    def __init__(self) -> None:
        self.model_version = "test-1"
        self.embed_version: str | None = None
        self.embedded: list[list[str]] = []
        self.version_calls = 0

    def embed(self, texts: list[str]) -> EmbedResult:
        self.embedded.append(list(texts))
        return EmbedResult(
            model_version=self.embed_version or self.model_version,
            embeddings=FakeModelClient().embed(texts).embeddings,
        )

    def version(self) -> str:
        self.version_calls += 1
        return self.model_version


class DownClient:
    def embed(self, texts: list[str]) -> EmbedResult:
        raise ModelUnavailableError("model service request failed")

    def version(self) -> str:
        raise ModelUnavailableError("model service unavailable")


@pytest.fixture
def inner() -> RecordingClient:
    return RecordingClient()


@pytest.fixture
def caching(
    inner: RecordingClient, redis_client: fakeredis.FakeRedis
) -> CachingModelClient:
    return CachingModelClient(inner, redis_client, ttl_seconds=TTL_SECONDS)


def vectors_for(texts: list[str]) -> list[list[float]]:
    return FakeModelClient().embed(texts).embeddings


def test_first_call_asks_the_model_for_every_text(
    caching: CachingModelClient, inner: RecordingClient
) -> None:
    result = caching.embed(["gamma delta", "alpha beta"])

    assert inner.embedded == [["gamma delta", "alpha beta"]]
    assert result.model_version == "test-1"
    assert result.embeddings == vectors_for(["gamma delta", "alpha beta"])


def test_identical_call_does_not_ask_the_model_again(
    caching: CachingModelClient, inner: RecordingClient
) -> None:
    first = caching.embed(["gamma delta", "alpha beta"])

    second = caching.embed(["gamma delta", "alpha beta"])

    assert inner.embedded == [["gamma delta", "alpha beta"]]
    assert second == first


def test_only_missing_texts_are_sent_and_order_is_kept(
    caching: CachingModelClient, inner: RecordingClient
) -> None:
    caching.embed(["gamma delta", "alpha beta"])

    result = caching.embed(["gamma delta", "epsilon zeta", "alpha beta"])

    assert inner.embedded == [["gamma delta", "alpha beta"], ["epsilon zeta"]]
    assert result.embeddings == vectors_for(
        ["gamma delta", "epsilon zeta", "alpha beta"]
    )


def test_a_repeated_text_is_sent_once(
    caching: CachingModelClient, inner: RecordingClient
) -> None:
    result = caching.embed(["gamma delta", "alpha beta", "gamma delta"])

    assert inner.embedded == [["gamma delta", "alpha beta"]]
    assert result.embeddings == vectors_for(
        ["gamma delta", "alpha beta", "gamma delta"]
    )


def test_a_new_model_version_misses_the_old_entries(
    caching: CachingModelClient,
    inner: RecordingClient,
    redis_client: fakeredis.FakeRedis,
) -> None:
    caching.embed(["alpha beta"])
    inner.model_version = "test-2"

    result = caching.embed(["alpha beta"])

    assert inner.embedded == [["alpha beta"], ["alpha beta"]]
    assert result.model_version == "test-2"
    assert redis_client.exists(embedding_key("test-1", "alpha beta")) == 1
    assert redis_client.exists(embedding_key("test-2", "alpha beta")) == 1
    assert redis_client.dbsize() == 2


def test_version_change_during_the_call_raises_and_caches_nothing(
    caching: CachingModelClient,
    inner: RecordingClient,
    redis_client: fakeredis.FakeRedis,
) -> None:
    inner.embed_version = "test-2"

    with pytest.raises(ModelUnavailableError, match="model version changed"):
        caching.embed(["alpha beta"])

    assert redis_client.dbsize() == 0


def test_entries_are_stored_as_json_with_a_ttl(
    caching: CachingModelClient, redis_client: fakeredis.FakeRedis
) -> None:
    caching.embed(["alpha beta"])

    key = embedding_key("test-1", "alpha beta")
    raw = redis_client.get(key)
    assert raw is not None
    assert json.loads(raw) == vectors_for(["alpha beta"])[0]
    assert 1 <= redis_client.ttl(key) <= TTL_SECONDS
    assert redis_client.dbsize() == 1


def test_embedding_key_depends_on_version_and_text() -> None:
    key = embedding_key("test-1", "alpha beta")

    assert key.startswith("embedding:test-1:")
    assert len(key) == len("embedding:test-1:") + 64
    assert key == embedding_key("test-1", "alpha beta")
    assert key != embedding_key("test-2", "alpha beta")
    assert key != embedding_key("test-1", "alpha  beta")
    assert "alpha" not in key


def test_cache_read_failure_falls_back_to_the_model(
    caching: CachingModelClient,
    inner: RecordingClient,
    redis_client: fakeredis.FakeRedis,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    def refuse(keys: list[str]) -> list[bytes | None]:
        raise redis.ConnectionError("down")

    monkeypatch.setattr(redis_client, "mget", refuse)

    with caplog.at_level(logging.WARNING):
        result = caching.embed(["alpha beta"])

    assert result.embeddings == vectors_for(["alpha beta"])
    assert inner.embedded == [["alpha beta"]]
    assert "embedding cache read failed" in caplog.text
    assert redis_client.dbsize() == 1


def test_cache_write_failure_still_returns_the_result(
    caching: CachingModelClient,
    inner: RecordingClient,
    redis_client: fakeredis.FakeRedis,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    def refuse() -> None:
        raise redis.ConnectionError("down")

    monkeypatch.setattr(redis_client, "pipeline", refuse)

    with caplog.at_level(logging.WARNING):
        result = caching.embed(["alpha beta"])

    assert result.embeddings == vectors_for(["alpha beta"])
    assert inner.embedded == [["alpha beta"]]
    assert "embedding cache write failed" in caplog.text
    assert redis_client.dbsize() == 0


def test_redis_down_still_returns_the_result(
    caching: CachingModelClient,
    inner: RecordingClient,
    redis_server: fakeredis.FakeServer,
) -> None:
    redis_server.connected = False

    result = caching.embed(["gamma delta", "alpha beta"])

    assert result.embeddings == vectors_for(["gamma delta", "alpha beta"])
    assert inner.embedded == [["gamma delta", "alpha beta"]]


def test_version_is_passed_through(
    caching: CachingModelClient, inner: RecordingClient
) -> None:
    assert caching.version() == "test-1"
    assert inner.version_calls == 1


def test_model_down_raises_model_unavailable(
    redis_client: fakeredis.FakeRedis,
) -> None:
    caching = CachingModelClient(DownClient(), redis_client, ttl_seconds=TTL_SECONDS)

    with pytest.raises(ModelUnavailableError):
        caching.embed(["alpha beta"])
    with pytest.raises(ModelUnavailableError):
        caching.version()


def test_full_hit_asks_for_the_version_once_and_never_embeds(
    caching: CachingModelClient, inner: RecordingClient
) -> None:
    caching.embed(["alpha beta"])
    inner.version_calls = 0

    caching.embed(["alpha beta"])

    assert inner.version_calls == 1
    assert inner.embedded == [["alpha beta"]]


def test_hits_and_misses_are_logged(
    caching: CachingModelClient, caplog: pytest.LogCaptureFixture
) -> None:
    caching.embed(["alpha beta"])

    with caplog.at_level(logging.INFO):
        caching.embed(["alpha beta", "gamma delta"])

    assert "embedding cache: 1 hits, 1 misses" in caplog.text


def test_empty_list_returns_no_embeddings(
    caching: CachingModelClient, inner: RecordingClient
) -> None:
    result = caching.embed([])

    assert result.embeddings == []
    assert inner.embedded == []
