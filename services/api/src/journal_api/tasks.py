from celery import Task

from journal_api.analysis_store import open_analysis_store
from journal_api.catalog import read_journals_file
from journal_api.celery_app import celery_app
from journal_api.config import get_settings
from journal_api.model_client.base import ModelUnavailableError
from journal_api.model_client.factory import open_model_client
from journal_api.processing import process_analysis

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
        open_analysis_store(settings) as analysis_store,
    ):
        process_analysis(
            analysis_id,
            analysis_store,
            model_client,
            journals,
            top_k=settings.top_k,
            final_attempt=final_attempt,
        )
