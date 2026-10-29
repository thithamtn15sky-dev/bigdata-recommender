from fastapi import APIRouter, HTTPException, Query

from app import config, state
from app.schemas.response import UserHistory, UserPage, UserRecommendations
from app.services.dataset_service import to_date

router = APIRouter(prefix="/api/users", tags=["users"])


def _require_user(user_id: str) -> None:
    if not state.get().dataset.has_user(user_id):
        raise HTTPException(status_code=404, detail=f"User not found: {user_id}")


@router.get("", response_model=UserPage)
def list_users(
    search: str | None = Query(None, description="Tìm theo một phần user_id (không phân biệt hoa thường)"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    sort: str = Query("ratings", pattern="^(ratings|id)$",
                      description="ratings: nhiều đánh giá trước; id: theo user_id"),
) -> dict:
    return state.get().dataset.search_users(search, page, limit, sort)


@router.get("/{user_id}/history", response_model=UserHistory)
def user_history(user_id: str,
                 limit: int = Query(50, ge=1, le=config.HISTORY_LIMIT_MAX)) -> dict:
    _require_user(user_id)
    s = state.get()
    h = s.dataset.user_history(user_id)
    rec = s.recommender
    profile = s.dataset.user_summary(user_id)
    splits = ["test" if rec.available and rec.is_test(user_id, i) else "train" for i in h["item_id"]]
    profile["n_test"] = splits.count("test") if rec.available else None
    profile["n_train"] = splits.count("train") if rec.available else None

    rows = list(zip(h["item_id"], h["rating"], h["timestamp"], splits))
    rows.reverse()
    items = [
        {**s.products.lookup(item), "rating": float(r), "timestamp": int(ts),
         "date": to_date(ts), "split": sp if rec.available else "unknown"}
        for item, r, ts, sp in rows[:limit]
    ]
    return {"user": profile, "total": len(rows), "returned": len(items), "items": items}


@router.get("/{user_id}/recommendations", response_model=UserRecommendations)
def user_recommendations(user_id: str,
                         k: int = Query(10, ge=1, le=config.K_MAX)) -> dict:
    _require_user(user_id)
    s = state.get()
    rec = s.recommender
    if not rec.available:
        raise HTTPException(status_code=503, detail=rec.missing_message())
    history = s.dataset.user_history(user_id)["item_id"].tolist()
    recs = rec.recommend(user_id, history, k)
    if recs is None:
        raise HTTPException(status_code=404,
                            detail=f"User {user_id} has no latent factor in the Implicit ALS artifact")
    n_test = sum(1 for i in history if rec.is_test(user_id, i))
    return {
        "user_id": user_id,
        "k": k,
        "model": "Implicit ALS",
        "score_meaning": "Preference score = user_factor · item_factor (not a predicted star rating).",
        "excluded_train_items": len(history) - n_test,
        "hits_in_test_set": sum(r["in_test_set"] for r in recs),
        "n_test_items": n_test,
        "recommendations": [{**s.products.lookup(r["item_id"]), **r} for r in recs],
    }
