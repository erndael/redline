from fastapi import APIRouter

from journal_api.deps import JournalsDep, ModelClientDep
from journal_api.matching import suggest_journals
from journal_api.schemas import Manuscript, SuggestionsResponse

router = APIRouter(prefix="/v1")


@router.post("/suggestions")
def suggestions(
    journals: JournalsDep, model_client: ModelClientDep, manuscript: Manuscript
) -> SuggestionsResponse:
    return suggest_journals(model_client, manuscript, journals)
