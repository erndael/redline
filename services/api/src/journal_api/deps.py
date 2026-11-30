from typing import Annotated

from fastapi import Depends, Request

from journal_api.schemas import Journal


def get_journals(request: Request) -> list[Journal]:
    return request.app.state.journals


JournalsDep = Annotated[list[Journal], Depends(get_journals)]
