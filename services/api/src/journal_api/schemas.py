from enum import StrEnum
from typing import Annotated, Literal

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


class Suggestion(BaseModel):
    journal: Journal
    score: float


class SuggestionsResponse(BaseModel):
    model_version: str
    suggestions: list[Suggestion]


class AnalysisStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class Analysis(BaseModel):
    id: str
    status: AnalysisStatus
    manuscript: Manuscript
    result: SuggestionsResponse | None = None
    error: str | None = None


class AnalysisResponse(BaseModel):
    id: str
    status: AnalysisStatus
    result: SuggestionsResponse | None = None
    error: str | None = None


class ErrorCode(StrEnum):
    VALIDATION_ERROR = "validation_error"
    ANALYSIS_NOT_FOUND = "analysis_not_found"
    NOT_FOUND = "not_found"
    METHOD_NOT_ALLOWED = "method_not_allowed"
    INTERNAL_ERROR = "internal_error"
    HTTP_ERROR = "http_error"
    SERVICE_UNAVAILABLE = "service_unavailable"


class ErrorDetail(BaseModel):
    field: str
    message: str


class ErrorResponse(BaseModel):
    code: ErrorCode
    message: str
    details: list[ErrorDetail]


class HealthResponse(BaseModel):
    status: Literal["ok"]


class ReadyResponse(BaseModel):
    status: Literal["ready"]
    model_version: str
