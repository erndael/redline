from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from journal_api.catalog import read_journals_file
from journal_api.config import MODEL_SERVICE_URL
from journal_api.model_client.http import HttpModelClient
from journal_api.routes import journals, suggestions


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.journals = read_journals_file()
    model_client = HttpModelClient(MODEL_SERVICE_URL)
    app.state.model_client = model_client
    try:
        yield
    finally:
        model_client.close()


app = FastAPI(lifespan=lifespan)
app.include_router(journals.router)
app.include_router(suggestions.router)
