from pathlib import Path

import pytest
from pydantic import ValidationError

from journal_api.config import Settings, get_settings

ENV_EXAMPLE_PATH = Path(__file__).parent.parent / ".env.example"


def test_defaults() -> None:
    settings = Settings()

    assert settings.model_service_url == "http://127.0.0.1:8001"
    assert settings.model_client == "http"
    assert settings.model_timeout_seconds == 10.0
    assert settings.top_k == 5
    assert settings.redis_url == "redis://127.0.0.1:6379/0"
    assert settings.redis_timeout_seconds == 2.0
    assert settings.analysis_ttl_seconds == 86_400
    assert settings.embedding_cache_ttl_seconds == 604_800


def test_environment_variables_override_defaults(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("JOURNAL_API_MODEL_SERVICE_URL", "http://model:9000")
    monkeypatch.setenv("JOURNAL_API_MODEL_CLIENT", "fake")
    monkeypatch.setenv("JOURNAL_API_MODEL_TIMEOUT_SECONDS", "2.5")
    monkeypatch.setenv("JOURNAL_API_TOP_K", "3")
    monkeypatch.setenv("JOURNAL_API_REDIS_URL", "redis://127.0.0.1:6380/0")
    monkeypatch.setenv("JOURNAL_API_REDIS_TIMEOUT_SECONDS", "1.5")
    monkeypatch.setenv("JOURNAL_API_ANALYSIS_TTL_SECONDS", "86300")
    monkeypatch.setenv("JOURNAL_API_EMBEDDING_CACHE_TTL_SECONDS", "3600")

    settings = Settings()

    assert settings.model_service_url == "http://model:9000"
    assert settings.model_client == "fake"
    assert settings.model_timeout_seconds == 2.5
    assert settings.top_k == 3
    assert settings.redis_url == "redis://127.0.0.1:6380/0"
    assert settings.redis_timeout_seconds == 1.5
    assert settings.analysis_ttl_seconds == 86_300
    assert settings.embedding_cache_ttl_seconds == 3_600


def test_variables_without_the_prefix_are_ignored(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TOP_K", "3")

    assert Settings().top_k == 5


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("JOURNAL_API_MODEL_CLIENT", "grpc"),
        ("JOURNAL_API_TOP_K", "0"),
        ("JOURNAL_API_TOP_K", "-1"),
        ("JOURNAL_API_TOP_K", "five"),
        ("JOURNAL_API_MODEL_TIMEOUT_SECONDS", "0"),
        ("JOURNAL_API_MODEL_TIMEOUT_SECONDS", "-1"),
        ("JOURNAL_API_REDIS_TIMEOUT_SECONDS", "0"),
        ("JOURNAL_API_REDIS_TIMEOUT_SECONDS", "-1"),
        ("JOURNAL_API_ANALYSIS_TTL_SECONDS", "-1"),
        ("JOURNAL_API_ANALYSIS_TTL_SECONDS", "0"),
        ("JOURNAL_API_EMBEDDING_CACHE_TTL_SECONDS", "0"),
        ("JOURNAL_API_EMBEDDING_CACHE_TTL_SECONDS", "-1"),
    ],
)
def test_invalid_values_are_rejected(
    monkeypatch: pytest.MonkeyPatch, name: str, value: str
) -> None:
    monkeypatch.setenv(name, value)

    with pytest.raises(ValidationError):
        Settings()


def test_get_settings_returns_the_same_object_every_time() -> None:
    assert get_settings() is get_settings()


def test_env_example_documents_every_setting() -> None:
    documented = {
        line.split("=", 1)[0]
        for line in ENV_EXAMPLE_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }
    expected = {f"JOURNAL_API_{name.upper()}" for name in Settings.model_fields}

    assert documented == expected


def test_env_example_holds_the_default_values(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    defaults = Settings()
    monkeypatch.setitem(Settings.model_config, "env_file", ENV_EXAMPLE_PATH)

    assert Settings() == defaults
