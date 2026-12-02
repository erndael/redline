from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import redis
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from journal_api.analysis_store import RedisAnalysisStore
from journal_api.catalog import read_journals_file
from journal_api.config import get_settings
from journal_api.model_client.base import ModelUnavailableError
from journal_api.model_client.factory import open_model_client
from journal_api.routes import analyses, journals, suggestions


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    app.state.journals = read_journals_file()
    settings = get_settings()
    with (
        open_model_client(settings) as model_client,
        redis.Redis.from_url(settings.redis_url) as redis_client,
    ):
        app.state.model_client = model_client
        app.state.analysis_store = RedisAnalysisStore(
            redis_client, settings.analysis_ttl_seconds
        )
        yield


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
app.include_router(analyses.router)
