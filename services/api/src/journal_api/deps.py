import logging
from collections.abc import Callable
from typing import Annotated, cast

from fastapi import Depends, Request

from journal_api.analysis_store import RedisAnalysisStore
from journal_api.config import Settings, get_settings
from journal_api.model_client.base import ModelClient
from journal_api.schemas import Journal

logger = logging.getLogger(__name__)

EnqueueAnalysis = Callable[[str], None]


def _enqueue_nowhere(analysis_id: str) -> None:
    logger.warning("no queue configured: analysis %s stays pending", analysis_id)


def get_enqueue_analysis() -> EnqueueAnalysis:
    return _enqueue_nowhere


EnqueueAnalysisDep = Annotated[EnqueueAnalysis, Depends(get_enqueue_analysis)]


SettingsDep = Annotated[Settings, Depends(get_settings)]


def get_journals(request: Request) -> list[Journal]:
    return cast(list[Journal], request.app.state.journals)


JournalsDep = Annotated[list[Journal], Depends(get_journals)]


def get_model_client(request: Request) -> ModelClient:
    return cast(ModelClient, request.app.state.model_client)


ModelClientDep = Annotated[ModelClient, Depends(get_model_client)]


def get_analysis_store(request: Request) -> RedisAnalysisStore:
    return cast(RedisAnalysisStore, request.app.state.analysis_store)


AnalysisStoreDep = Annotated[RedisAnalysisStore, Depends(get_analysis_store)]
