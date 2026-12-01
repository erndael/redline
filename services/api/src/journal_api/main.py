from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from journal_api.catalog import read_journals_file
from journal_api.config import MODEL_SERVICE_URL
from journal_api.model_client.base import ModelUnavailableError
from journal_api.model_client.http import HttpModelClient
from journal_api.routes import journals, suggestions


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    app.state.journals = read_journals_file()
    model_client = HttpModelClient(MODEL_SERVICE_URL)
    app.state.model_client = model_client
    try:
        yield
    finally:
        model_client.close()


app = FastAPI(lifespan=lifespan)


@app.exception_handler(ModelUnavailableError)
async def handle_model_unavailable(
    request: Request, exc: ModelUnavailableError
) -> JSONResponse:
    return JSONResponse(
        status_code=503, content={"detail": "model service unavailable"}
    )


app.include_router(journals.router)
app.include_router(suggestions.router)
