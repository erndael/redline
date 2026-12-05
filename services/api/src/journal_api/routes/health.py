from fastapi import APIRouter

from journal_api.deps import AnalysisStoreDep, ModelClientDep
from journal_api.errors import error_responses
from journal_api.schemas import HealthResponse, ReadyResponse

router = APIRouter()


@router.get("/health")
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get("/ready", responses=error_responses(503))
def ready(store: AnalysisStoreDep, model: ModelClientDep) -> ReadyResponse:
    store.ping()
    return ReadyResponse(status="ready", model_version=model.version())
