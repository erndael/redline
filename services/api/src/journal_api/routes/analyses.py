from fastapi import APIRouter

from journal_api.deps import AnalysisStoreDep, EnqueueAnalysisDep
from journal_api.errors import ApiError, error_responses
from journal_api.schemas import Analysis, AnalysisResponse, ErrorCode, Manuscript

router = APIRouter(prefix="/v1", responses=error_responses(422))


def _to_response(analysis: Analysis) -> AnalysisResponse:
    return AnalysisResponse(
        id=analysis.id,
        status=analysis.status,
        result=analysis.result,
        error=analysis.error,
    )


@router.post("/analyses", status_code=202)
def create_analysis(
    store: AnalysisStoreDep, enqueue: EnqueueAnalysisDep, manuscript: Manuscript
) -> AnalysisResponse:
    analysis = store.create(manuscript)
    enqueue(analysis.id)

    return _to_response(analysis)


@router.get("/analyses/{analysis_id}", responses=error_responses(404))
def get_analysis(store: AnalysisStoreDep, analysis_id: str) -> AnalysisResponse:
    analysis = store.get(analysis_id)
    if analysis is None:
        raise ApiError(404, ErrorCode.ANALYSIS_NOT_FOUND, "analysis not found")

    return _to_response(analysis)
