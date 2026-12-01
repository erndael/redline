import pytest

from journal_api.config import Settings
from journal_api.model_client.factory import open_model_client
from journal_api.model_client.fake import FakeModelClient
from journal_api.model_client.http import HttpModelClient


def test_fake_setting_yields_the_fake_client() -> None:
    settings = Settings(model_client="fake")

    with open_model_client(settings) as model_client:
        assert isinstance(model_client, FakeModelClient)


def test_http_setting_yields_the_http_client() -> None:
    settings = Settings(model_client="http")

    with open_model_client(settings) as model_client:
        assert isinstance(model_client, HttpModelClient)


def test_http_client_is_closed_when_the_block_ends() -> None:
    settings = Settings(model_client="http")

    with open_model_client(settings) as model_client:
        pass

    with pytest.raises(RuntimeError, match="closed"):
        model_client.embed(["anything"])


def test_http_client_is_closed_even_if_the_block_raises() -> None:
    settings = Settings(model_client="http")

    with (
        pytest.raises(ValueError, match="boom"),
        open_model_client(settings) as model_client,
    ):
        raise ValueError("boom")

    with pytest.raises(RuntimeError, match="closed"):
        model_client.embed(["anything"])
