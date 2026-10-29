from fastapi import APIRouter

from app import state
from app.schemas.response import Overview

router = APIRouter(prefix="/api", tags=["overview"])


@router.get("/overview", response_model=Overview)
def overview() -> dict:
    return state.get().dataset.overview()
