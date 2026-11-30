import httpx
from fastapi import APIRouter

from journal_api.config import MODEL_SERVICE_URL, TOP_K
from journal_api.deps import JournalsDep
from journal_api.ranking import rank_journals
from journal_api.schemas import (
    EmbedResponse,
    Manuscript,
    Suggestion,
    SuggestionsResponse,
)

router = APIRouter(prefix="/v1")


@router.post("/suggestions")
def suggestions(journals: JournalsDep, manuscript: Manuscript) -> SuggestionsResponse:
    manuscript_text = f"{manuscript.title}. {manuscript.abstract}"
    texts = [manuscript_text, *(journal.description for journal in journals)]

    response = httpx.post(
        f"{MODEL_SERVICE_URL}/embed", json={"texts": texts}, timeout=10.0
    )
    response.raise_for_status()
    result = EmbedResponse.model_validate(response.json())

    manuscript_vector = result.embeddings[0]
    journal_vectors = result.embeddings[1:]
    ranked = rank_journals(manuscript_vector, journal_vectors, TOP_K)

    return SuggestionsResponse(
        model_version=result.model_version,
        suggestions=[
            Suggestion(journal=journals[index], score=score) for index, score in ranked
        ],
    )
