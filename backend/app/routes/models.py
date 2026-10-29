from fastapi import APIRouter

from app import state

router = APIRouter(prefix="/api/models", tags=["models"])


@router.get("/rating")
def rating_models() -> dict:
    return state.get().models.rating()


@router.get("/ranking")
def ranking_models() -> dict:
    return state.get().models.ranking()
