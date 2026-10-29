from __future__ import annotations

import csv
import json
from collections import defaultdict

import numpy as np

from app import config

REQUIRED_FILES = ["user_factors.npy", "user_ids.json", "item_factors.npy",
                  "item_ids.json", "test_ratings.csv", "meta.json"]


class RecommendationService:
    def __init__(self) -> None:
        d = config.IMPLICIT_ALS_DIR
        self.missing = [f for f in REQUIRED_FILES if not (d / f).exists()]
        if self.missing:
            return
        self.meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
        self.user_factors = np.load(d / "user_factors.npy")
        self.item_factors = np.load(d / "item_factors.npy")
        self.user_ids: list[str] = json.loads((d / "user_ids.json").read_text())
        self.item_ids: list[str] = json.loads((d / "item_ids.json").read_text())
        self.user_pos = {u: i for i, u in enumerate(self.user_ids)}
        self.item_pos = {it: i for i, it in enumerate(self.item_ids)}
        self.test_items: dict[str, set[str]] = defaultdict(set)
        with open(d / "test_ratings.csv", newline="") as f:
            for row in csv.DictReader(f):
                self.test_items[row["user_id"]].add(row["item_id"])

    @property
    def available(self) -> bool:
        return not self.missing

    def missing_message(self) -> str:
        files = ", ".join(f"data/artifacts/implicit_als/{f}" for f in self.missing)
        return f"Missing artifact: {files}. Run `make up && make export-recommender`."

    def info(self) -> dict:
        if not self.available:
            return {"available": False, "missing": self.missing}
        return {
            "available": True,
            "model": self.meta["model"],
            "params": self.meta["params"],
            "n_user_factors": len(self.user_ids),
            "n_item_factors": len(self.item_ids),
            "rank": int(self.item_factors.shape[1]),
            "exported_at": self.meta["exported_at"],
        }

    def is_test(self, user_id: str, item_id: str) -> bool:
        return item_id in self.test_items.get(user_id, ())

    def recommend(self, user_id: str, history_items: list[str], k: int) -> list[dict] | None:
        u = self.user_pos.get(user_id)
        if u is None:
            return None
        test = self.test_items.get(user_id, set())
        train_seen = [self.item_pos[i] for i in history_items if i not in test and i in self.item_pos]

        scores = self.item_factors @ self.user_factors[u]
        scores[train_seen] = -np.inf
        top = np.argpartition(-scores, k)[:k]
        top = sorted(top.tolist(), key=lambda j: (-float(scores[j]), j))
        return [
            {"rank": r + 1, "item_id": self.item_ids[j], "score": round(float(scores[j]), 6),
             "in_test_set": self.item_ids[j] in test}
            for r, j in enumerate(top)
        ]
