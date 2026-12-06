import logging

from journal_api.analysis_store import RedisAnalysisStore
from journal_api.matching import suggest_journals
from journal_api.model_client.base import ModelClient, ModelUnavailableError
from journal_api.schemas import Journal

logger = logging.getLogger(__name__)


def process_analysis(
    analysis_id: str,
    store: RedisAnalysisStore,
    model_client: ModelClient,
    journals: list[Journal],
    *,
    top_k: int,
    final_attempt: bool,
) -> None:
    analysis = store.get(analysis_id)
    if analysis is None:
        logger.warning("analysis %s not found, skipping", analysis_id)
        return
    store.mark_running(analysis_id)
    try:
        suggestions = suggest_journals(
            model_client, analysis.manuscript, journals, top_k
        )
        store.mark_done(analysis_id, suggestions)
    except ModelUnavailableError as exc:
        if not final_attempt:
            logger.warning(
                "analysis %s failed: model unavailable: %s, retrying", analysis_id, exc
            )
            raise
        logger.warning("analysis %s failed: model unavailable: %s", analysis_id, exc)
        store.mark_failed(analysis_id, "model service unavailable")
    except Exception:
        logger.exception("analysis %s failed unexpectedly", analysis_id)
        store.mark_failed(analysis_id, "internal error")
        raise
