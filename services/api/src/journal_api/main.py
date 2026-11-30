from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

import httpx
from fastapi import Depends, FastAPI, Request
from pydantic import BaseModel, StringConstraints, TypeAdapter

from journal_api.ranking import rank_journals

MODEL_SERVICE_URL = "http://127.0.0.1:8001"
TOP_K = 5


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.journals = read_journals_file()
    yield


app = FastAPI(lifespan=lifespan)


class Journal(BaseModel):
    id: str
    name: str
    field: str
    description: str


def get_journals(request: Request) -> list[Journal]:
    return request.app.state.journals


JournalsDep = Annotated[list[Journal], Depends(get_journals)]


JOURNALS_PATH = Path(__file__).parent / "data" / "journals.json"


def read_journals_file() -> list[Journal]:
    journals = TypeAdapter(list[Journal]).validate_json(
        JOURNALS_PATH.read_text(encoding="utf-8")
    )
    return journals


class JournalList(BaseModel):
    journals: list[Journal]


@app.get("/v1/journals")
def list_journals(journals: JournalsDep) -> JournalList:
    return JournalList(journals=journals)


Title = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)
]
Abstract = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5_000)
]


class Manuscript(BaseModel):
    title: Title
    abstract: Abstract


class EmbedResponse(BaseModel):
    model_version: str
    embeddings: list[list[float]]


class Suggestion(BaseModel):
    journal: Journal
    score: float


class SuggestionsResponse(BaseModel):
    model_version: str
    suggestions: list[Suggestion]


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
