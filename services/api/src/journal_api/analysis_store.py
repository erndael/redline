from collections.abc import Generator
from contextlib import contextmanager
from uuid import uuid4

import redis

from journal_api.config import Settings
from journal_api.schemas import (
    Analysis,
    AnalysisStatus,
    Manuscript,
    SuggestionsResponse,
)


def analysis_key(analysis_id: str) -> str:
    return f"analysis:{analysis_id}"


class AnalysisNotFoundError(Exception):
    pass


class StoreUnavailableError(Exception):
    """Redis could not be reached."""


class RedisAnalysisStore:
    def __init__(self, client: redis.Redis, ttl_seconds: int) -> None:
        self._client = client
        self._ttl_seconds = ttl_seconds

    def create(self, manuscript: Manuscript) -> Analysis:
        analysis = Analysis(
            id=str(uuid4()), manuscript=manuscript, status=AnalysisStatus.PENDING
        )
        self._save(analysis)
        return analysis

    def get(self, analysis_id: str) -> Analysis | None:
        try:
            raw_analysis = self._client.get(analysis_key(analysis_id))
        except (redis.ConnectionError, redis.TimeoutError) as exc:
            raise StoreUnavailableError("analysis store unavailable") from exc
        if raw_analysis is None:
            return None
        return Analysis.model_validate_json(raw_analysis)

    def delete(self, analysis_id: str) -> None:
        try:
            self._client.delete(analysis_key(analysis_id))
        except (redis.ConnectionError, redis.TimeoutError) as exc:
            raise StoreUnavailableError("analysis store unavailable") from exc

    def ping(self) -> None:
        try:
            self._client.ping()
        except (redis.ConnectionError, redis.TimeoutError) as exc:
            raise StoreUnavailableError("analysis store unavailable") from exc

    def mark_running(self, analysis_id: str) -> None:
        analysis = self._load(analysis_id)
        analysis.status = AnalysisStatus.RUNNING
        analysis.result = None
        analysis.error = None
        self._save(analysis)

    def mark_done(self, analysis_id: str, result: SuggestionsResponse) -> None:
        analysis = self._load(analysis_id)
        analysis.status = AnalysisStatus.DONE
        analysis.result = result
        analysis.error = None
        self._save(analysis)

    def mark_failed(self, analysis_id: str, error: str) -> None:
        analysis = self._load(analysis_id)
        analysis.status = AnalysisStatus.FAILED
        analysis.result = None
        analysis.error = error
        self._save(analysis)

    def _save(self, analysis: Analysis) -> None:
        try:
            self._client.set(
                analysis_key(analysis.id),
                analysis.model_dump_json(),
                ex=self._ttl_seconds,
            )
        except (redis.ConnectionError, redis.TimeoutError) as exc:
            raise StoreUnavailableError("analysis store unavailable") from exc

    def _load(self, analysis_id: str) -> Analysis:
        analysis = self.get(analysis_id)
        if analysis is None:
            raise AnalysisNotFoundError(analysis_id)
        return analysis


@contextmanager
def open_analysis_store(settings: Settings) -> Generator[RedisAnalysisStore]:
    with redis.Redis.from_url(
        settings.redis_url,
        socket_timeout=settings.redis_timeout_seconds,
        socket_connect_timeout=settings.redis_timeout_seconds,
    ) as client:
        yield RedisAnalysisStore(client, settings.analysis_ttl_seconds)
