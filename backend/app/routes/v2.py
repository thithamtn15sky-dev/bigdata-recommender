from __future__ import annotations

import json
from collections import Counter

from fastapi import APIRouter, HTTPException, Query

from app import config, metrics, state
from app.schemas.v2 import (BrandCount, CategoryCount, Overview, ProductDetail, ProductPage, Recommendations,
                            UserDetail, UserHistory, UserPage)
from app.services import infra_service, ops_service
from app.services.dataset_service import to_date

router = APIRouter(prefix="/api/v2", tags=["v2"])
SCORE_NOTE = "score = tổng LLR từ các sản phẩm trong lịch sử của user; không phải số sao dự đoán"


def _mahout():
    m = state.get().mahout
    if not m.loaded:
        raise HTTPException(503, f"Missing artifact: {', '.join(m.missing)}. Run `make mahout-experiment`.")
    return m


def _require_user(user_id: str) -> None:
    if not state.get().dataset.has_user(user_id):
        raise HTTPException(404, f"User not found: {user_id}")


@router.get("/overview", response_model=Overview)
def overview() -> dict:
    s = state.get()
    ov = s.dataset.overview()
    met = json.loads((config.MAHOUT_RESULTS_DIR / "runs" / config.MAHOUT_RUN / "metrics.json").read_text())
    c = met["models"]["cco_llr"]
    info = s.mahout.info()
    return {
        "users": ov["total_users"], "products": ov["total_items"], "ratings": ov["total_ratings"],
        "products_with_metadata": len(s.products.products), "average_rating": ov["average_rating"],
        "date_min": ov["date_min"], "date_max": ov["date_max"],
        "recommendation_coverage": {
            "user_coverage": c["user_coverage"], "eligible_users": c["eligible_users"],
            "users_with_recs": c["users_with_recs"],
            "definition": ops_service.DEFINITIONS["user_coverage"], "split": "per_user (test set)",
        },
        "model": {"name": "CCO-LLR", "engine": "Apache Mahout 14.1", "run": config.MAHOUT_RUN, "k": 100},
        "service": {"api": "ok", "recommender_loaded": info.get("loaded"),
                    "indicator_items": info.get("indicator_items"), "indicator_nnz": info.get("indicator_nnz")},
    }


@router.get("/products", response_model=ProductPage)
def products(search: str | None = Query(None, max_length=100),
             brand: str | None = Query(None, max_length=100),
             has_image: bool | None = None,
             category: str | None = Query(None, max_length=100),
             page: int = Query(1, ge=1),
             limit: int = Query(24, ge=1, le=config.PRODUCTS_LIMIT_MAX)) -> dict:
    return state.get().catalog.search(search, brand, has_image, page, limit, category)


@router.get("/products/brands", response_model=list[BrandCount])
def brands(limit: int = Query(50, ge=1, le=500)) -> list[dict]:
    return state.get().catalog.top_brands(limit)


@router.get("/products/categories", response_model=list[CategoryCount])
def categories(limit: int = Query(30, ge=1, le=200)) -> list[dict]:
    return state.get().catalog.top_categories(limit)


@router.get("/products/{item_id}", response_model=ProductDetail)
def product(item_id: str) -> dict:
    s = state.get()
    d = s.catalog.detail(item_id)
    if d is None:
        raise HTTPException(404, f"Product not found: {item_id}")
    related = [{**s.catalog.card(i), "llr": round(v, 6)} for i, v in _mahout().neighbors(item_id, 10)]
    return {**d, "related": related,
            "related_source": f"Mahout CCO-LLR indicator ({config.MAHOUT_RUN}), sắp theo LLR giảm dần"}


@router.get("/users", response_model=UserPage)
def users(search: str | None = Query(None, max_length=64), page: int = Query(1, ge=1),
          limit: int = Query(20, ge=1, le=100), sort: str = Query("ratings", pattern="^(ratings|id)$")) -> dict:
    return state.get().dataset.search_users(search, page, limit, sort)


@router.get("/users/{user_id}", response_model=UserDetail)
def user(user_id: str) -> dict:
    _require_user(user_id)
    s = state.get()
    h = s.dataset.user_history(user_id)
    test = s.mahout.test_items.get(user_id, set())
    dist = Counter(int(r) for r in h["rating"])
    n_test = sum(1 for i in h["item_id"] if i in test)
    return {**{k: v for k, v in s.dataset.user_summary(user_id).items() if k != "n_five_star"},
            "n_train": len(h) - n_test, "n_test": n_test,
            "rating_distribution": [{"rating": k, "count": dist.get(k, 0)} for k in range(1, 6)]}


@router.get("/users/{user_id}/history", response_model=UserHistory)
def history(user_id: str, limit: int = Query(50, ge=1, le=config.HISTORY_LIMIT_MAX),
            split: str = Query("all", pattern="^(all|train|test)$")) -> dict:
    _require_user(user_id)
    s = state.get()
    test = s.mahout.test_items.get(user_id, set())
    h = s.dataset.user_history(user_id)
    rows = [(i, r, ts, "test" if i in test else "train")
            for i, r, ts in zip(h["item_id"], h["rating"], h["timestamp"])]
    rows = [x for x in reversed(rows) if split == "all" or x[3] == split]
    items = [{**s.catalog.card(i), "rating": float(r), "timestamp": int(ts), "date": to_date(ts), "split": sp}
             for i, r, ts, sp in rows[:limit]]
    return {"user_id": user_id, "split": split, "total": len(rows), "returned": len(items), "items": items}


@router.get("/recommendations/{user_id}", response_model=Recommendations)
def recommendations(user_id: str, k: int = Query(10, ge=1, le=config.K_MAX)) -> dict:
    _require_user(user_id)
    s = state.get()
    r = _mahout().recommend(user_id, k)
    items = []
    for it in r["items"]:
        because = [{"item_id": i, "title": s.products.lookup(i)["title"], "llr": round(v, 6)} for i, v in it["because"]]
        items.append({**s.catalog.card(it["item_id"]), "rank": it["rank"], "score": it["score"],
                      "in_test_set": it["in_test_set"], "because": because})
    return {"user_id": user_id, "k": k, "source": r["source"], "history_size": r["history_size"],
            "excluded_items": r["excluded_items"], "score_note": SCORE_NOTE,
            "latency_ms": r["latency_ms"], "items": items}


@router.get("/quality")
def quality() -> dict:
    return ops_service.quality()


@router.get("/data-ops")
def data_ops() -> dict:
    s = state.get()
    splits = ops_service._json(config.MAHOUT_SPLITS_JSON)
    return {
        "static": {
            "pipeline": s.dataset.pipeline()["steps"],
            "splits": (splits or {}).get("splits"),
            "dataset_checks": (splits or {}).get("dataset_checks"),
            "catalog": s.catalog.stats(),
            "hdfs_paths": {"dataset_parquet": config.HDFS_PARQUET_PATH,
                           "mahout_input": "hdfs://namenode:9000/data/recommender/mahout/input/<split>/",
                           "mahout_output": "hdfs://namenode:9000/data/recommender/mahout/output/<run>/"},
            "serving_run": config.MAHOUT_RUN,
        },
        "runs": ops_service.runs(),
        "live": {"hdfs": ops_service.hdfs_live()},
    }


@router.get("/health")
def health() -> dict:
    s = state.get()
    info = infra_service.infrastructure()
    return {
        "live": {**metrics.snapshot(), "measured_at": ops_service.NOW(),
                 "recommender": s.mahout.info(),
                 "hdfs": {k: v for k, v in ops_service.hdfs_live().items() if k in ("reachable", "latency_ms", "error")}},
        "static": {
            "versions": {"main_cluster": {"spark": info["versions"]["spark"], "hadoop": info["versions"]["hadoop"],
                                          "java": info["versions"]["java"]},
                         "mahout_cluster": {"mahout": "14.1", "spark": "2.4.5", "scala": "2.11.12", "java": "8",
                                            "hadoop_client": "2.7.3"}},
            "why_two_spark_clusters": "Mahout 14.1 chỉ có bản Scala 2.11, không chạy trên Spark 3.5.8/Scala 2.12; "
                                      "hai cụm dùng chung HDFS và mạng Docker.",
            "main_cluster_services": info["services"],
            "mahout_cluster_services": ops_service.mahout_cluster(),
            "spark_defaults": info["spark_defaults"],
            "resource_samples": ops_service.resource_samples(),
        },
    }
