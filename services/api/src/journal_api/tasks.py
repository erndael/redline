from journal_api.analysis_store import open_analysis_store
from journal_api.catalog import read_journals_file
from journal_api.celery_app import celery_app
from journal_api.config import get_settings
from journal_api.model_client.factory import open_model_client
from journal_api.processing import process_analysis


@celery_app.task(name="journal_api.process_analysis")
def process_analysis_task(analysis_id: str) -> None:
    journals = read_journals_file()
    settings = get_settings()
    with (
        open_model_client(settings) as model_client,
        open_analysis_store(settings) as analysis_store,
    ):
        process_analysis(
            analysis_id, analysis_store, model_client, journals, top_k=settings.top_k
        )
