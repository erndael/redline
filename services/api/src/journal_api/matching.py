from journal_api.config import TOP_K
from journal_api.model_client.base import ModelClient
from journal_api.ranking import rank_journals
from journal_api.schemas import (
    Journal,
    Manuscript,
    Suggestion,
    SuggestionsResponse,
)


def suggest_journals(
    model_client: ModelClient, manuscript: Manuscript, journals: list[Journal]
) -> SuggestionsResponse:
    manuscript_text = f"{manuscript.title}. {manuscript.abstract}"
    texts = [manuscript_text, *(journal.description for journal in journals)]

    result = model_client.embed(texts)

    manuscript_vector = result.embeddings[0]
    journal_vectors = result.embeddings[1:]
    ranked = rank_journals(manuscript_vector, journal_vectors, TOP_K)

    return SuggestionsResponse(
        model_version=result.model_version,
        suggestions=[
            Suggestion(journal=journals[index], score=score) for index, score in ranked
        ],
    )
