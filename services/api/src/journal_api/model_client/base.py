from typing import Protocol

from pydantic import BaseModel


class EmbedResult(BaseModel):
    model_version: str
    embeddings: list[list[float]]


class ModelClient(Protocol):
    def embed(self, texts: list[str]) -> EmbedResult: ...
    def version(self) -> str: ...


class ModelUnavailableError(Exception):
    """The model service could not be reached or returned an error."""
