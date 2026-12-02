import fakeredis
import pytest

from journal_api.analysis_store import (
    AnalysisNotFoundError,
    RedisAnalysisStore,
    analysis_key,
)
from journal_api.schemas import (
    Analysis,
    AnalysisStatus,
    Journal,
    Manuscript,
    Suggestion,
    SuggestionsResponse,
)

TTL_SECONDS = 60


@pytest.fixture
def redis_client() -> fakeredis.FakeRedis:
    return fakeredis.FakeRedis()


@pytest.fixture
def store(redis_client: fakeredis.FakeRedis) -> RedisAnalysisStore:
    return RedisAnalysisStore(redis_client, ttl_seconds=TTL_SECONDS)


@pytest.fixture
def oncology_manuscript() -> Manuscript:
    return Manuscript(
        title="Oncology manuscript", abstract="Content about tumours and cancer"
    )


@pytest.fixture
def suggestions() -> SuggestionsResponse:
    journal = Journal(
        id="oncology-letters",
        name="Oncology Letters",
        field="Oncology",
        description="Research on tumours and cancer.",
    )
    return SuggestionsResponse(
        model_version="fake-1",
        suggestions=[Suggestion(journal=journal, score=0.9)],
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


def test_key_expires(
    store: RedisAnalysisStore,
    redis_client: fakeredis.FakeRedis,
    oncology_manuscript: Manuscript,
) -> None:
    analysis = store.create(oncology_manuscript)

    ttl = redis_client.ttl(analysis_key(analysis.id))

    assert 1 <= ttl <= TTL_SECONDS
