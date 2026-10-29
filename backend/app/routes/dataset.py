from fastapi import APIRouter

from app import state
from app.schemas.response import RatingBucket

router = APIRouter(prefix="/api/dataset", tags=["dataset"])


@router.get("/stats")
def dataset_stats() -> dict:
    return state.get().dataset.stats_detail()


@router.get("/rating-distribution", response_model=list[RatingBucket])
def rating_distribution() -> list[dict]:
    return state.get().dataset.rating_distribution()
