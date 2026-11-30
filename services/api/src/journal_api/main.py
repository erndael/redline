from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI
from pydantic import TypeAdapter

from journal_api.deps import JournalsDep
from journal_api.ranking import rank_journals
from journal_api.schemas import (
    EmbedResponse,
    Journal,
    JournalList,
    Manuscript,
    Suggestion,
    SuggestionsResponse,
)

MODEL_SERVICE_URL = "http://127.0.0.1:8001"
TOP_K = 5


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.journals = read_journals_file()
    yield


app = FastAPI(lifespan=lifespan)


JOURNALS_PATH = Path(__file__).parent / "data" / "journals.json"


def read_journals_file() -> list[Journal]:
    journals = TypeAdapter(list[Journal]).validate_json(
        JOURNALS_PATH.read_text(encoding="utf-8")
    )
    return journals


@app.get("/v1/journals")
def list_journals(journals: JournalsDep) -> JournalList:
    return JournalList(journals=journals)


@app.post("/v1/suggestions")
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
