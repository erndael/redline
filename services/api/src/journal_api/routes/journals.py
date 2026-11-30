from fastapi import APIRouter

from journal_api.deps import JournalsDep
from journal_api.schemas import JournalList

router = APIRouter(prefix="/v1")


@router.get("/journals")
def list_journals(journals: JournalsDep) -> JournalList:
    return JournalList(journals=journals)
