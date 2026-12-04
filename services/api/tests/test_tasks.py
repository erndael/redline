from collections.abc import Generator
from contextlib import contextmanager

import pytest
from kombu.exceptions import OperationalError

from journal_api import tasks
from journal_api.analysis_store import RedisAnalysisStore
from journal_api.config import Settings
from journal_api.deps import QueueUnavailableError, get_enqueue_analysis
from journal_api.schemas import AnalysisStatus, Manuscript
from journal_api.tasks import process_analysis_task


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
