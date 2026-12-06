import fakeredis
import pytest

from journal_api.analysis_store import RedisAnalysisStore
from journal_api.model_client.base import EmbedResult, ModelUnavailableError
from journal_api.model_client.fake import FakeModelClient
from journal_api.processing import process_analysis
from journal_api.schemas import AnalysisStatus, Journal, Manuscript


class DownClient:
    def embed(self, texts: list[str]) -> EmbedResult:
        raise ModelUnavailableError("model service request failed")

    def version(self) -> str:
        raise ModelUnavailableError("model service request failed")


class BrokenClient:
    def embed(self, texts: list[str]) -> EmbedResult:
        raise RuntimeError("boom")

    def version(self) -> str:
        raise RuntimeError("boom")


class StatusSpyClient:
    def __init__(self, store: RedisAnalysisStore, analysis_id: str) -> None:
        self._store = store
        self._analysis_id = analysis_id
        self.status_during_embed: AnalysisStatus | None = None

    def embed(self, texts: list[str]) -> EmbedResult:
        analysis = self._store.get(self._analysis_id)
        assert analysis is not None
        self.status_during_embed = analysis.status
        return FakeModelClient().embed(texts)

    def version(self) -> str:
        return FakeModelClient().version()


@pytest.fixture
def climate_manuscript() -> Manuscript:
    return Manuscript(
        title="Climate and atmosphere", abstract="weather and climate research"
    )


def test_process_analysis_ends_done(
    store: RedisAnalysisStore, journals: list[Journal], climate_manuscript: Manuscript
) -> None:
    analysis = store.create(climate_manuscript)

    process_analysis(
        analysis.id, store, FakeModelClient(), journals, top_k=3, final_attempt=True
    )

    got = store.get(analysis.id)
    assert got is not None
    assert got.status == AnalysisStatus.DONE
    assert got.result is not None
    assert len(got.result.suggestions) == 3
    assert got.result.model_version == "fake-1"
    assert got.result.suggestions[0].journal.id == "climate-and-atmosphere"


def test_model_down_ends_failed(
    store: RedisAnalysisStore, journals: list[Journal], climate_manuscript: Manuscript
) -> None:
    analysis = store.create(climate_manuscript)

    process_analysis(
        analysis.id, store, DownClient(), journals, top_k=3, final_attempt=True
    )

    got = store.get(analysis.id)
    assert got is not None
    assert got.result is None
    assert got.status == AnalysisStatus.FAILED
    assert got.error == "model service unavailable"


def test_unexpected_error_ends_failed_and_re_raises(
    store: RedisAnalysisStore, journals: list[Journal], climate_manuscript: Manuscript
) -> None:
    analysis = store.create(climate_manuscript)

    with pytest.raises(RuntimeError, match="boom"):
        process_analysis(
            analysis.id, store, BrokenClient(), journals, top_k=3, final_attempt=True
        )

    got = store.get(analysis.id)
    assert got is not None
    assert got.result is None
    assert got.status == AnalysisStatus.FAILED
    assert got.error == "internal error"


def test_unknown_id_does_nothing(
    store: RedisAnalysisStore,
    redis_client: fakeredis.FakeRedis,
    journals: list[Journal],
) -> None:
    # DownClient raises if the model is called, so returning normally proves
    # the model was never reached.
    process_analysis(
        "unknown-id", store, DownClient(), journals, top_k=3, final_attempt=True
    )

    assert redis_client.dbsize() == 0


def test_status_is_running_while_model_is_called(
    store: RedisAnalysisStore, journals: list[Journal], climate_manuscript: Manuscript
) -> None:
    analysis = store.create(climate_manuscript)

    spy = StatusSpyClient(store, analysis.id)

    process_analysis(analysis.id, store, spy, journals, top_k=3, final_attempt=True)

    assert spy.status_during_embed == AnalysisStatus.RUNNING


def test_final_attempt_false_raise_with_running_status(
    store: RedisAnalysisStore, journals: list[Journal], climate_manuscript: Manuscript
) -> None:
    analysis = store.create(climate_manuscript)

    with pytest.raises(ModelUnavailableError):
        process_analysis(
            analysis.id, store, DownClient(), journals, top_k=3, final_attempt=False
        )

    got = store.get(analysis.id)

    assert got is not None
    assert got.status == AnalysisStatus.RUNNING
    assert got.error is None
