import os
from collections.abc import Iterator

import fakeredis
import pytest
from fastapi.testclient import TestClient

from journal_api.analysis_store import RedisAnalysisStore
from journal_api.catalog import read_journals_file
from journal_api.config import Settings, get_settings
from journal_api.deps import (
    get_analysis_store,
    get_enqueue_analysis,
    get_model_client,
)
from journal_api.main import app
from journal_api.model_client.fake import FakeModelClient
from journal_api.schemas import Journal, Suggestion, SuggestionsResponse

TTL_SECONDS = 60


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Keep local configuration out of every test.

    Without this, a local .env file or a JOURNAL_API_* variable in the shell
    would change the settings, and a test could pass on one machine only.
    """
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    for name in list(os.environ):
        if name.startswith("JOURNAL_API_"):
            monkeypatch.delenv(name)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def enqueued() -> list[str]:
    return []


@pytest.fixture
def client(store: RedisAnalysisStore, enqueued: list[str]) -> Iterator[TestClient]:
    app.dependency_overrides[get_analysis_store] = lambda: store
    app.dependency_overrides[get_enqueue_analysis] = lambda: enqueued.append
    app.dependency_overrides[get_model_client] = lambda: FakeModelClient()
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def redis_server() -> fakeredis.FakeServer:
    return fakeredis.FakeServer()


@pytest.fixture
def redis_client(redis_server: fakeredis.FakeServer) -> fakeredis.FakeRedis:
    return fakeredis.FakeRedis(server=redis_server)


@pytest.fixture
def store(redis_client: fakeredis.FakeRedis) -> RedisAnalysisStore:
    return RedisAnalysisStore(redis_client, ttl_seconds=TTL_SECONDS)


@pytest.fixture
def journals() -> list[Journal]:
    return read_journals_file()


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
