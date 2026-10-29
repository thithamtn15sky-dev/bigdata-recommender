import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import config, state
from app.main import app

FIXED_USERS = ["A3HFQE02MDPC6I", "AWPODHOB4GFWL", "A2LTYEYGKBYXRR"]


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def train_items():
    t = pd.read_csv(config.MAHOUT_SPLIT_DIR / "train.csv", names=["u", "i", "r", "t"], dtype=str)
    return t.groupby("u")["i"].apply(set).to_dict()


@pytest.fixture(scope="module")
def reference_recs():
    ref = {}
    with open(config.MAHOUT_REFERENCE_RECS, encoding="utf-8") as f:
        for line in f:
            u, _, rest = line.rstrip("\n").partition("\t")
            if u in FIXED_USERS:
                ref[u] = [x.rsplit(":", 1)[0] for x in rest.split(",")] if rest else []
    return ref


@pytest.mark.parametrize("path", [
    "/api/v2/overview", "/api/v2/products?limit=5", "/api/v2/products?search=iphone%20case&limit=3",
    "/api/v2/products/brands?limit=5", "/api/v2/users?limit=3", "/api/v2/quality", "/api/v2/data-ops",
    "/api/v2/health", f"/api/v2/users/{FIXED_USERS[0]}", f"/api/v2/users/{FIXED_USERS[0]}/history?split=test",
    f"/api/v2/recommendations/{FIXED_USERS[0]}?k=10",
])
def test_endpoints_ok(client, path):
    r = client.get(path)
    assert r.status_code == 200, r.text


def test_unknown_user_and_item_404(client):
    assert client.get("/api/v2/users/NOT_A_USER").status_code == 404
    assert client.get("/api/v2/recommendations/NOT_A_USER").status_code == 404
    assert client.get("/api/v2/products/NOT_AN_ASIN").status_code == 404


def test_bad_params_422(client):
    assert client.get(f"/api/v2/recommendations/{FIXED_USERS[0]}?k=0").status_code == 422
    assert client.get(f"/api/v2/recommendations/{FIXED_USERS[0]}?k=51").status_code == 422
    assert client.get("/api/v2/products?limit=1000").status_code == 422
    assert client.get(f"/api/v2/users/{FIXED_USERS[0]}/history?split=xyz").status_code == 422


@pytest.mark.parametrize("user", FIXED_USERS)
def test_recommendations_exclude_train(client, train_items, user):
    r = client.get(f"/api/v2/recommendations/{user}?k=50").json()
    assert r["source"] == "cco_llr"
    assert not ({x["item_id"] for x in r["items"]} & train_items[user])
    scores = [x["score"] for x in r["items"]]
    assert scores == sorted(scores, reverse=True)


@pytest.mark.parametrize("user", FIXED_USERS)
def test_top10_matches_mahout_output(client, reference_recs, user):
    r = client.get(f"/api/v2/recommendations/{user}?k=10").json()
    assert {x["item_id"] for x in r["items"]} == set(reference_recs[user][:10])


def test_because_items_are_in_history(client, train_items):
    u = FIXED_USERS[1]
    r = client.get(f"/api/v2/recommendations/{u}?k=10").json()
    for it in r["items"]:
        assert it["because"], "mỗi gợi ý CCO phải có ít nhất một sản phẩm đóng góp điểm"
        assert all(b["item_id"] in train_items[u] for b in it["because"])


def test_popularity_fallback_without_history(client):
    m = state.get().mahout
    r = m.recommend("__no_history_user__", 10)
    assert r["source"] == "popularity_fallback"
    assert len(r["items"]) == 10
    assert all(not x["because"] for x in r["items"])
    top = [m.item_pos[x["item_id"]] for x in r["items"]]
    assert list(np.array(top)) == list(m.popular_order[:10])


def test_quality_has_no_rmse_and_keeps_global(client):
    q = client.get("/api/v2/quality").json()
    names = {m["name"] for m in q["models"]}
    assert names == {"cco_llr", "cooc_count", "popularity"}
    assert "rmse" not in str(q["models"]).lower()
    assert q["robustness_global"]["models"], "kết quả global phải được giữ"
    for m in q["models"]:
        assert 0 <= m["user_coverage"] <= 1 and 0 <= m["catalog_coverage_at_10"] <= 1


def test_health_self_check(client):
    h = client.get("/api/v2/health").json()
    sc = h["live"]["recommender"]["self_check"]
    assert sc["available"] and sc["users"] == config.SELF_CHECK_USERS


def test_category_filter(client):
    cats = client.get("/api/v2/products/categories?limit=10").json()
    assert cats and all(c["category"] != "Cell Phones & Accessories" for c in cats)
    name, count = cats[0]["category"], cats[0]["count"]
    page = client.get("/api/v2/products", params={"category": name, "limit": 5}).json()
    assert page["total"] == count
    for p in page["items"]:
        assert name in p["categories"]
    none = client.get("/api/v2/products", params={"category": "Không có danh mục này"}).json()
    assert none["total"] == 0
