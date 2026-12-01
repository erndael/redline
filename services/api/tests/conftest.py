import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from journal_api.config import Settings, get_settings
from journal_api.deps import get_model_client
from journal_api.main import app
from journal_api.model_client.fake import FakeModelClient


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Keep the developer's own configuration out of every test.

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
def client() -> Iterator[TestClient]:
    app.dependency_overrides[get_model_client] = lambda: FakeModelClient()
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
