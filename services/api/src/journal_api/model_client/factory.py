from collections.abc import Generator
from contextlib import contextmanager

from journal_api.config import Settings
from journal_api.model_client.base import ModelClient
from journal_api.model_client.fake import FakeModelClient
from journal_api.model_client.http import HttpModelClient


@contextmanager
def open_model_client(settings: Settings) -> Generator[ModelClient]:
    if settings.model_client == "fake":
        yield FakeModelClient()
        return

    client = HttpModelClient(
        settings.model_service_url, timeout=settings.model_timeout_seconds
    )
    try:
        yield client
    finally:
        client.close()
