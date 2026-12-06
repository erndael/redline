import fakeredis
import pytest
import redis

from journal_api.analysis_store import (
    AnalysisNotFoundError,
    RedisAnalysisStore,
    StoreUnavailableError,
    analysis_key,
    open_analysis_store,
)
from journal_api.config import Settings
from journal_api.schemas import (
    Analysis,
    AnalysisStatus,
    Manuscript,
    SuggestionsResponse,
)


@pytest.fixture
def oncology_manuscript() -> Manuscript:
    return Manuscript(
        title="Oncology manuscript", abstract="Content about tumours and cancer"
    )


def test_create_returns_pending_analysis(
    store: RedisAnalysisStore, oncology_manuscript: Manuscript
) -> None:
    expected_manuscript = oncology_manuscript.model_copy()

    analysis = store.create(oncology_manuscript)

    assert analysis.status == AnalysisStatus.PENDING
    assert analysis.manuscript == expected_manuscript
    assert analysis.result is None
    assert analysis.error is None


def test_create_gives_different_ids(
    store: RedisAnalysisStore, oncology_manuscript: Manuscript
) -> None:
    first = store.create(oncology_manuscript)
    second = store.create(oncology_manuscript)

    assert first.id != second.id


def test_get_returns_what_create_stored(
    store: RedisAnalysisStore, oncology_manuscript: Manuscript
) -> None:
    created = store.create(oncology_manuscript)

    assert store.get(created.id) == created


def test_get_on_unknown_id_returns_none(store: RedisAnalysisStore) -> None:
    assert store.get("unknown-id") is None


def test_mark_running_sets_the_status(
    store: RedisAnalysisStore, oncology_manuscript: Manuscript
) -> None:
    analysis = store.create(oncology_manuscript)

    store.mark_running(analysis.id)

    assert store.get(analysis.id) == Analysis(
        id=analysis.id,
        status=AnalysisStatus.RUNNING,
        manuscript=oncology_manuscript,
    )


def test_mark_done_stores_the_result(
    store: RedisAnalysisStore,
    oncology_manuscript: Manuscript,
    suggestions: SuggestionsResponse,
) -> None:
    analysis = store.create(oncology_manuscript)

    store.mark_done(analysis.id, suggestions)

    assert store.get(analysis.id) == Analysis(
        id=analysis.id,
        status=AnalysisStatus.DONE,
        manuscript=oncology_manuscript,
        result=suggestions,
    )


def test_mark_failed_stores_the_error(
    store: RedisAnalysisStore, oncology_manuscript: Manuscript
) -> None:
    analysis = store.create(oncology_manuscript)

    store.mark_failed(analysis.id, "model service unavailable")

    assert store.get(analysis.id) == Analysis(
        id=analysis.id,
        status=AnalysisStatus.FAILED,
        manuscript=oncology_manuscript,
        error="model service unavailable",
    )


def test_mark_running_clears_a_previous_error(
    store: RedisAnalysisStore, oncology_manuscript: Manuscript
) -> None:
    analysis = store.create(oncology_manuscript)
    store.mark_failed(analysis.id, "model service unavailable")

    store.mark_running(analysis.id)

    assert store.get(analysis.id) == Analysis(
        id=analysis.id,
        status=AnalysisStatus.RUNNING,
        manuscript=oncology_manuscript,
    )


def test_mark_running_clears_a_previous_result(
    store: RedisAnalysisStore,
    oncology_manuscript: Manuscript,
    suggestions: SuggestionsResponse,
) -> None:
    analysis = store.create(oncology_manuscript)
    store.mark_done(analysis.id, suggestions)

    store.mark_running(analysis.id)

    assert store.get(analysis.id) == Analysis(
        id=analysis.id,
        status=AnalysisStatus.RUNNING,
        manuscript=oncology_manuscript,
    )


def test_mark_done_clears_a_previous_error(
    store: RedisAnalysisStore,
    oncology_manuscript: Manuscript,
    suggestions: SuggestionsResponse,
) -> None:
    analysis = store.create(oncology_manuscript)
    store.mark_failed(analysis.id, "model service unavailable")

    store.mark_done(analysis.id, suggestions)

    assert store.get(analysis.id) == Analysis(
        id=analysis.id,
        status=AnalysisStatus.DONE,
        manuscript=oncology_manuscript,
        result=suggestions,
    )


def test_mark_failed_clears_a_previous_result(
    store: RedisAnalysisStore,
    oncology_manuscript: Manuscript,
    suggestions: SuggestionsResponse,
) -> None:
    analysis = store.create(oncology_manuscript)
    store.mark_done(analysis.id, suggestions)

    store.mark_failed(analysis.id, "model service unavailable")

    assert store.get(analysis.id) == Analysis(
        id=analysis.id,
        status=AnalysisStatus.FAILED,
        manuscript=oncology_manuscript,
        error="model service unavailable",
    )


def test_marks_on_unknown_id_raise(
    store: RedisAnalysisStore,
    redis_client: fakeredis.FakeRedis,
    suggestions: SuggestionsResponse,
) -> None:
    with pytest.raises(AnalysisNotFoundError, match="unknown-id"):
        store.mark_running("unknown-id")

    with pytest.raises(AnalysisNotFoundError, match="unknown-id"):
        store.mark_done("unknown-id", suggestions)

    with pytest.raises(AnalysisNotFoundError, match="unknown-id"):
        store.mark_failed("unknown-id", "model service unavailable")

    assert redis_client.dbsize() == 0


def test_get_raises_store_unavailable_when_redis_is_down(
    store: RedisAnalysisStore, redis_server: fakeredis.FakeServer
) -> None:
    redis_server.connected = False

    with pytest.raises(StoreUnavailableError) as raised:
        store.get("id")

    assert isinstance(raised.value.__cause__, redis.ConnectionError)


def test_delete_raises_store_unavailable_when_redis_is_down(
    store: RedisAnalysisStore, redis_server: fakeredis.FakeServer
) -> None:
    redis_server.connected = False

    with pytest.raises(StoreUnavailableError) as raised:
        store.delete("id")

    assert isinstance(raised.value.__cause__, redis.ConnectionError)


def test_save_raises_store_unavailable_when_redis_is_down(
    store: RedisAnalysisStore,
    redis_server: fakeredis.FakeServer,
    oncology_manuscript: Manuscript,
) -> None:
    redis_server.connected = False

    with pytest.raises(StoreUnavailableError) as raised:
        store.create(oncology_manuscript)

    assert isinstance(raised.value.__cause__, redis.ConnectionError)


def test_a_redis_timeout_raises_store_unavailable(
    store: RedisAnalysisStore,
    redis_client: fakeredis.FakeRedis,
    oncology_manuscript: Manuscript,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def time_out(*args: object, **kwargs: object) -> None:
        raise redis.TimeoutError("timed out")

    for command in ("get", "set", "delete", "ping"):
        monkeypatch.setattr(redis_client, command, time_out)

    with pytest.raises(StoreUnavailableError) as raised:
        store.get("id")
    assert isinstance(raised.value.__cause__, redis.TimeoutError)

    with pytest.raises(StoreUnavailableError) as raised:
        store.create(oncology_manuscript)
    assert isinstance(raised.value.__cause__, redis.TimeoutError)

    with pytest.raises(StoreUnavailableError) as raised:
        store.delete("id")
    assert isinstance(raised.value.__cause__, redis.TimeoutError)

    with pytest.raises(StoreUnavailableError) as raised:
        store.ping()
    assert isinstance(raised.value.__cause__, redis.TimeoutError)


def test_ping_passes_when_redis_is_up(store: RedisAnalysisStore) -> None:
    store.ping()


def test_ping_raises_store_unavailable_when_redis_is_down(
    store: RedisAnalysisStore, redis_server: fakeredis.FakeServer
) -> None:
    redis_server.connected = False

    with pytest.raises(StoreUnavailableError) as raised:
        store.ping()

    assert isinstance(raised.value.__cause__, redis.ConnectionError)


def test_delete_removes_the_analysis(
    store: RedisAnalysisStore,
    redis_client: fakeredis.FakeRedis,
    oncology_manuscript: Manuscript,
) -> None:
    kept = store.create(oncology_manuscript)
    deleted = store.create(oncology_manuscript)

    store.delete(deleted.id)

    assert store.get(deleted.id) is None
    assert store.get(kept.id) == kept
    assert redis_client.dbsize() == 1


def test_delete_on_unknown_id_does_nothing(
    store: RedisAnalysisStore,
    redis_client: fakeredis.FakeRedis,
    oncology_manuscript: Manuscript,
) -> None:
    kept = store.create(oncology_manuscript)

    store.delete("unknown-id")

    assert store.get(kept.id) == kept
    assert redis_client.dbsize() == 1


def test_key_expires(
    redis_client: fakeredis.FakeRedis, oncology_manuscript: Manuscript
) -> None:
    store = RedisAnalysisStore(redis_client, ttl_seconds=60)
    analysis = store.create(oncology_manuscript)

    ttl = redis_client.ttl(analysis_key(analysis.id))

    assert 1 <= ttl <= 60


def test_open_analysis_store_applies_the_configured_timeouts() -> None:
    settings = Settings(redis_timeout_seconds=1.5)

    with open_analysis_store(settings) as opened_store:
        connection_kwargs = opened_store._client.get_connection_kwargs()

    assert connection_kwargs["socket_timeout"] == 1.5
    assert connection_kwargs["socket_connect_timeout"] == 1.5
