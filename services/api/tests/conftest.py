from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from journal_api.deps import get_model_client
from journal_api.main import app
from journal_api.model_client.fake import FakeModelClient


@pytest.fixture
def client() -> Iterator[TestClient]:
    app.dependency_overrides[get_model_client] = lambda: FakeModelClient()
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
