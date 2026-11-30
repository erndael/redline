from typing import Annotated

from pydantic import BaseModel, StringConstraints


class Journal(BaseModel):
    id: str
    name: str
    field: str
    description: str


class JournalList(BaseModel):
    journals: list[Journal]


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
