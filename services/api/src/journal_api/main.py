from contextlib import asynccontextmanager

from fastapi import FastAPI

from journal_api.catalog import read_journals_file
from journal_api.routes import journals, suggestions


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.journals = read_journals_file()
    yield


app = FastAPI(lifespan=lifespan)
app.include_router(journals.router)
app.include_router(suggestions.router)
