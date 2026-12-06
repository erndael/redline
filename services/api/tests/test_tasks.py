from collections.abc import Generator
from contextlib import contextmanager

import pytest
from kombu.exceptions import OperationalError

from journal_api import tasks
from journal_api.analysis_store import RedisAnalysisStore
from journal_api.celery_app import celery_app
from journal_api.config import Settings
from journal_api.deps import QueueUnavailableError, get_enqueue_analysis
from journal_api.model_client.base import (
    EmbedResult,
    ModelClient,
    ModelUnavailableError,
)
from journal_api.model_client.fake import FakeModelClient
from journal_api.schemas import AnalysisStatus, Manuscript
from journal_api.tasks import MAX_RETRIES, process_analysis_task


class FailingClient:
    def __init__(self, failures: int) -> None:
        self._failures = failures
        self.calls = 0

    def embed(self, texts: list[str]) -> EmbedResult:
        self.calls += 1
        if self.calls <= self._failures:
            raise ModelUnavailableError("model service request failed")
        return FakeModelClient().embed(texts)

    def version(self) -> str:
        return FakeModelClient().version()


class CountingBrokenClient:
    def __init__(self) -> None:
        self.calls = 0

    def embed(self, texts: list[str]) -> EmbedResult:
        self.calls += 1
        raise RuntimeError("boom")

    def version(self) -> str:
        raise RuntimeError("boom")


ALWAYS = 1_000


@pytest.fixture
def analysis_id(store: RedisAnalysisStore, monkeypatch: pytest.MonkeyPatch) -> str:
    @contextmanager
    def open_fake_store(settings: Settings) -> Generator[RedisAnalysisStore]:
        yield store

    monkeypatch.setattr(tasks, "open_analysis_store", open_fake_store)
    analysis = store.create(
        Manuscript(title="climate and weather", abstract="climate and weather research")
    )
    return analysis.id


def use_model_client(
    monkeypatch: pytest.MonkeyPatch, model_client: ModelClient
) -> None:
    @contextmanager
    def open_given_client(settings: Settings) -> Generator[ModelClient]:
        yield model_client

    monkeypatch.setattr(tasks, "open_model_client", open_given_client)


def test_task_processes_the_analysis_with_the_configured_settings(
    store: RedisAnalysisStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    @contextmanager
    def open_fake_store(settings: Settings) -> Generator[RedisAnalysisStore]:
        yield store

    monkeypatch.setattr(tasks, "open_analysis_store", open_fake_store)
    monkeypatch.setenv("JOURNAL_API_MODEL_CLIENT", "fake")
    monkeypatch.setenv("JOURNAL_API_TOP_K", "2")

    analysis = store.create(
        Manuscript(title="climate and weather", abstract="climate and weather research")
    )

    tasks.process_analysis_task(analysis.id)

    got = store.get(analysis.id)
    assert got is not None
    assert got.status == AnalysisStatus.DONE
    assert got.result is not None
    assert got.result.model_version == "fake-1"
    assert len(got.result.suggestions) == 2


def test_default_enqueue_sends_the_task(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[str] = []
    monkeypatch.setattr(process_analysis_task, "delay", sent.append)

    enqueue = get_enqueue_analysis()
    enqueue("analysis-1")

    assert sent == ["analysis-1"]


def test_default_enqueue_raises_queue_unavailable_when_the_broker_is_down(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def refuse(analysis_id: str) -> None:
        raise OperationalError("connection refused")

    monkeypatch.setattr(process_analysis_task, "delay", refuse)

    enqueue = get_enqueue_analysis()
    with pytest.raises(QueueUnavailableError) as raised:
        enqueue("analysis-1")

    assert isinstance(raised.value.__cause__, OperationalError)


def test_task_name_is_stable() -> None:
    assert process_analysis_task.name == "journal_api.process_analysis"


def test_task_retries_until_the_model_answers(
    store: RedisAnalysisStore, analysis_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    failing_client = FailingClient(failures=2)
    use_model_client(monkeypatch, failing_client)

    result = process_analysis_task.apply(args=(analysis_id,))

    got = store.get(analysis_id)
    assert got is not None
    assert got.status == AnalysisStatus.DONE
    assert got.error is None
    assert got.result is not None
    assert got.result.model_version == "fake-1"
    assert failing_client.calls == 3
    assert result.successful()


def test_task_marks_failed_after_the_last_retry(
    store: RedisAnalysisStore, analysis_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    failing_client = FailingClient(failures=ALWAYS)
    use_model_client(monkeypatch, failing_client)

    result = process_analysis_task.apply(args=(analysis_id,))

    got = store.get(analysis_id)
    assert got is not None
    assert got.status == AnalysisStatus.FAILED
    assert got.error == "model service unavailable"
    assert got.result is None
    assert failing_client.calls == MAX_RETRIES + 1
    assert result.successful()


def test_task_can_still_succeed_on_the_last_attempt(
    store: RedisAnalysisStore, analysis_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    failing_client = FailingClient(failures=MAX_RETRIES)
    use_model_client(monkeypatch, failing_client)

    process_analysis_task.apply(args=(analysis_id,))

    got = store.get(analysis_id)
    assert got is not None
    assert got.status == AnalysisStatus.DONE
    assert got.result is not None
    assert failing_client.calls == MAX_RETRIES + 1


def test_task_honours_its_max_retries(
    store: RedisAnalysisStore, analysis_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    failing_client = FailingClient(failures=ALWAYS)
    use_model_client(monkeypatch, failing_client)
    monkeypatch.setattr(process_analysis_task, "max_retries", 1)

    process_analysis_task.apply(args=(analysis_id,))

    got = store.get(analysis_id)
    assert got is not None
    assert got.status == AnalysisStatus.FAILED
    assert got.error == "model service unavailable"
    assert failing_client.calls == 2


def test_retry_counter_above_the_maximum_still_marks_failed(
    store: RedisAnalysisStore, analysis_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    failing_client = FailingClient(failures=ALWAYS)
    use_model_client(monkeypatch, failing_client)

    result = process_analysis_task.apply(args=(analysis_id,), retries=MAX_RETRIES + 1)

    got = store.get(analysis_id)
    assert got is not None
    assert got.status == AnalysisStatus.FAILED
    assert got.error == "model service unavailable"
    assert failing_client.calls == 1
    assert result.successful()


def test_task_does_not_retry_an_unexpected_error(
    store: RedisAnalysisStore, analysis_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    broken = CountingBrokenClient()
    use_model_client(monkeypatch, broken)

    result = process_analysis_task.apply(args=(analysis_id,))

    got = store.get(analysis_id)
    assert got is not None
    assert got.status == AnalysisStatus.FAILED
    assert got.error == "internal error"
    assert broken.calls == 1
    assert result.failed()
    assert isinstance(result.result, RuntimeError)


def test_called_directly_the_task_raises_instead_of_retrying(
    store: RedisAnalysisStore, analysis_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    failing_client = FailingClient(failures=ALWAYS)
    use_model_client(monkeypatch, failing_client)

    with pytest.raises(ModelUnavailableError):
        process_analysis_task(analysis_id)

    got = store.get(analysis_id)
    assert got is not None
    assert got.status == AnalysisStatus.RUNNING
    assert failing_client.calls == 1


def test_broker_connection_has_socket_timeouts() -> None:
    assert celery_app.conf.broker_transport_options == {
        "socket_timeout": 2.0,
        "socket_connect_timeout": 2.0,
    }
