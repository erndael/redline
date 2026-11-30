from pathlib import Path

from pydantic import TypeAdapter

from journal_api.schemas import Journal

JOURNALS_PATH = Path(__file__).parent / "data" / "journals.json"


def read_journals_file() -> list[Journal]:
    journals = TypeAdapter(list[Journal]).validate_json(
        JOURNALS_PATH.read_text(encoding="utf-8")
    )
    return journals
