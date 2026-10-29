from fastapi import APIRouter

from app import state
from app.services import infra_service

router = APIRouter(prefix="/api", tags=["performance"])


@router.get("/performance")
def performance() -> dict:
    s = state.get()
    return {
        "training": s.models.training(),
        "infrastructure": infra_service.infrastructure(),
        "serving": {
            "recommender": s.recommender.info(),
            "product_metadata": s.products.info(),
            "note": "The API never starts Spark per request: data, results and latent factors are loaded once at startup.",
        },
    }
