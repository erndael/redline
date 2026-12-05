from collections.abc import Callable
from typing import Annotated, cast

from fastapi import Depends, Request
from kombu.exceptions import OperationalError

from journal_api.analysis_store import RedisAnalysisStore
from journal_api.config import Settings, get_settings
from journal_api.model_client.base import ModelClient
from journal_api.schemas import Journal
from journal_api.tasks import process_analysis_task


class QueueUnavailableError(Exception):
    pass


EnqueueAnalysis = Callable[[str], None]


def _enqueue_with_celery(analysis_id: str) -> None:
    try:
        process_analysis_task.delay(analysis_id)
    except OperationalError as exc:
        raise QueueUnavailableError("celery unavailable") from exc


def get_enqueue_analysis() -> EnqueueAnalysis:
    return _enqueue_with_celery


EnqueueAnalysisDep = Annotated[EnqueueAnalysis, Depends(get_enqueue_analysis)]


SettingsDep = Annotated[Settings, Depends(get_settings)]


def get_journals(request: Request) -> list[Journal]:
    return cast(list[Journal], request.app.state.journals)


JournalsDep = Annotated[list[Journal], Depends(get_journals)]


def get_analysis_store(request: Request) -> RedisAnalysisStore:
    return cast(RedisAnalysisStore, request.app.state.analysis_store)


AnalysisStoreDep = Annotated[RedisAnalysisStore, Depends(get_analysis_store)]


def get_model_client(request: Request) -> ModelClient:
    return cast(ModelClient, request.app.state.model_client)


ModelClientDep = Annotated[ModelClient, Depends(get_model_client)]
