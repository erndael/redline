from typing import Annotated, cast

from fastapi import Depends, Request

from journal_api.model_client.base import ModelClient
from journal_api.schemas import Journal


def get_journals(request: Request) -> list[Journal]:
    return cast(list[Journal], request.app.state.journals)


JournalsDep = Annotated[list[Journal], Depends(get_journals)]


def get_model_client(request: Request) -> ModelClient:
    return cast(ModelClient, request.app.state.model_client)


ModelClientDep = Annotated[ModelClient, Depends(get_model_client)]
