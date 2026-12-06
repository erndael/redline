from celery import Task

from journal_api.analysis_store import RedisAnalysisStore
from journal_api.catalog import read_journals_file
from journal_api.celery_app import celery_app
from journal_api.config import get_settings
from journal_api.model_client.base import ModelUnavailableError
from journal_api.model_client.caching import CachingModelClient
from journal_api.model_client.factory import open_model_client
from journal_api.processing import process_analysis
from journal_api.redis_client import open_redis_client

MAX_RETRIES = 3
RETRY_BACKOFF_SECONDS = 2
RETRY_BACKOFF_MAX_SECONDS = 30


@celery_app.task(
    bind=True,
    name="journal_api.process_analysis",
    autoretry_for=(ModelUnavailableError,),
    max_retries=MAX_RETRIES,
    retry_backoff=RETRY_BACKOFF_SECONDS,
    retry_backoff_max=RETRY_BACKOFF_MAX_SECONDS,
    retry_jitter=True,
)
def process_analysis_task(self: Task[[str], None], analysis_id: str) -> None:
    assert self.max_retries is not None
    final_attempt = self.request.retries >= self.max_retries
    journals = read_journals_file()
    settings = get_settings()
    with (
        open_model_client(settings) as model_client,
        open_redis_client(settings) as redis_client,
    ):
        analysis_store = RedisAnalysisStore(redis_client, settings.analysis_ttl_seconds)
        caching_client = CachingModelClient(
            model_client, redis_client, settings.embedding_cache_ttl_seconds
        )
        process_analysis(
            analysis_id,
            analysis_store,
            caching_client,
            journals,
            top_k=settings.top_k,
            final_attempt=final_attempt,
        )
