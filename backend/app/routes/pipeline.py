from fastapi import APIRouter

from app import state

router = APIRouter(prefix="/api", tags=["pipeline"])


@router.get("/pipeline")
def pipeline() -> dict:
    return state.get().dataset.pipeline()
