from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from pydantic import BaseModel, Field
from sentence_transformers import SentenceTransformer

MODEL_NAME = "all-MiniLM-L6-v2"
MODEL_VERSION = "all-MiniLM-L6-v2@1"


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.model = SentenceTransformer(MODEL_NAME)
    yield


app = FastAPI(lifespan=lifespan)


def get_model(request: Request) -> SentenceTransformer:
    return request.app.state.model


ModelDep = Annotated[SentenceTransformer, Depends(get_model)]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


class InfoResponse(BaseModel):
    model: str
    version: str
    dimensions: int


@app.get("/info")
def info(model: ModelDep) -> InfoResponse:
    dimensions = model.get_embedding_dimension()
    if dimensions is None:
        raise RuntimeError("model does not report an embedding dimension")

    return InfoResponse(
        model=MODEL_NAME,
        version=MODEL_VERSION,
        dimensions=dimensions,
    )


Text = Annotated[str, Field(min_length=1, max_length=10000)]


class EmbedRequest(BaseModel):
    texts: list[Text] = Field(min_length=1, max_length=64)


class EmbedResponse(BaseModel):
    model_version: str
    embeddings: list[list[float]]


@app.post("/embed")
def embed(model: ModelDep, payload: EmbedRequest) -> EmbedResponse:
    embeddings = model.encode(payload.texts, normalize_embeddings=True).tolist()
    return EmbedResponse(
        model_version=MODEL_VERSION,
        embeddings=embeddings,
    )
