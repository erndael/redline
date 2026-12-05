from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from journal_api.analysis_store import open_analysis_store
from journal_api.catalog import read_journals_file
from journal_api.config import get_settings
from journal_api.errors import register_error_handlers
from journal_api.model_client.factory import open_model_client
from journal_api.routes import analyses, health, journals


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    app.state.journals = read_journals_file()
    settings = get_settings()
    with (
        open_model_client(settings) as model_client,
        open_analysis_store(settings) as analysis_store,
    ):
        app.state.analysis_store = analysis_store
        app.state.model_client = model_client
        yield


app = FastAPI(lifespan=lifespan)
register_error_handlers(app)

app.include_router(journals.router)
app.include_router(analyses.router)
app.include_router(health.router)
