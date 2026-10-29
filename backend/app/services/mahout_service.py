from __future__ import annotations

import random
import time

import numpy as np
import pandas as pd

from app import config

COLS = ["user_id", "item_id", "rating", "timestamp"]


class MahoutService:
    def __init__(self) -> None:
        t0 = time.time()
        missing = [p for p in (config.MAHOUT_INDICATOR, config.MAHOUT_SPLIT_DIR / "train.csv",
                               config.MAHOUT_SPLIT_DIR / "test.csv") if not p.exists()]
        self.missing = [str(p.relative_to(config.PROJECT_ROOT)) for p in missing]
        self.loaded = not missing
        self.self_check: dict | None = None
        if not self.loaded:
            return

        train = pd.read_csv(config.MAHOUT_SPLIT_DIR / "train.csv", names=COLS,
                            dtype={"user_id": str, "item_id": str})
        test = pd.read_csv(config.MAHOUT_SPLIT_DIR / "test.csv", names=COLS,
                           dtype={"user_id": str, "item_id": str})

        self.item_ids = np.array(sorted(train["item_id"].unique()))
        self.item_pos = {it: i for i, it in enumerate(self.item_ids)}
        n = len(self.item_ids)

        indptr = np.zeros(n + 1, dtype=np.int64)
        rows: list[tuple[np.ndarray, np.ndarray]] = [(np.empty(0, np.int32), np.empty(0))] * n
        with open(config.MAHOUT_INDICATOR, encoding="utf-8") as f:
            for line in f:
                item, _, rest = line.rstrip("\n").partition("\t")
                if not rest:
                    continue
                pairs = [p.rsplit(":", 1) for p in rest.split(",")]
                idx = np.fromiter((self.item_pos[p[0]] for p in pairs), dtype=np.int32, count=len(pairs))
                val = np.fromiter((float(p[1]) for p in pairs), dtype=np.float64, count=len(pairs))
                order = np.argsort(idx)
                rows[self.item_pos[item]] = (idx[order], val[order])
        for i, (idx, _) in enumerate(rows):
            indptr[i + 1] = indptr[i] + len(idx)
        self.indptr = indptr
        self.indices = np.concatenate([r[0] for r in rows]).astype(np.int32)
        self.data = np.concatenate([r[1] for r in rows])

        train["pos"] = train["item_id"].map(self.item_pos).astype(np.int32)
        self.history = {u: g.to_numpy() for u, g in train.groupby("user_id")["pos"]}
        self.test_items = test.groupby("user_id")["item_id"].apply(set).to_dict()
        counts = np.bincount(train["pos"].to_numpy(), minlength=n)
        self.popularity = counts
        self.popular_order = np.lexsort((np.arange(n), -counts))
        self.n_train_rows = int(len(train))
        self.n_test_rows = int(len(test))
        self.load_seconds = round(time.time() - t0, 2)
        self._run_self_check()

    def neighbors(self, item_id: str, limit: int = 10) -> list[tuple[str, float]]:
        i = self.item_pos.get(item_id)
        if i is None:
            return []
        s, e = self.indptr[i], self.indptr[i + 1]
        idx, val = self.indices[s:e], self.data[s:e]
        order = np.lexsort((idx, -val))[:limit]
        return [(str(self.item_ids[idx[o]]), float(val[o])) for o in order]

    def _scores(self, hist: np.ndarray) -> np.ndarray:
        scores = np.zeros(len(self.item_ids))
        for j in hist:
            s, e = self.indptr[j], self.indptr[j + 1]
            scores[self.indices[s:e]] += self.data[s:e]
        return scores

    def _because_all(self, hist: np.ndarray, targets: np.ndarray, limit: int = 3) -> dict[int, list[tuple[str, float]]]:
        contrib: dict[int, list[tuple[str, float]]] = {int(t): [] for t in targets}
        tset = np.asarray(targets)
        for j in hist:
            s, e = self.indptr[j], self.indptr[j + 1]
            row = self.indices[s:e]
            hit = np.flatnonzero(np.isin(row, tset, assume_unique=True))
            for p in hit:
                contrib[int(row[p])].append((str(self.item_ids[j]), float(self.data[s + p])))
        return {t: sorted(v, key=lambda x: (-x[1], x[0]))[:limit] for t, v in contrib.items()}

    def recommend(self, user_id: str, k: int) -> dict:
        t0 = time.perf_counter()
        hist = self.history.get(user_id, np.empty(0, dtype=np.int32))
        test = self.test_items.get(user_id, set())
        source = "cco_llr"
        items: list[dict] = []
        if len(hist):
            scores = self._scores(hist)
            scores[hist] = 0.0
            cand = np.flatnonzero(scores > 0)
            if len(cand):
                top = cand[np.lexsort((cand, -scores[cand]))][:k]
                items = [{"index": int(i), "score": float(scores[i])} for i in top]
        if not items:
            source = "popularity_fallback"
            seen = set(hist.tolist())
            top = [i for i in self.popular_order[: k + len(seen)] if i not in seen][:k]
            items = [{"index": int(i), "score": float(self.popularity[i])} for i in top]
        because = (self._because_all(hist, np.array([it["index"] for it in items], dtype=np.int32))
                   if source == "cco_llr" else {})
        result = []
        for rank, it in enumerate(items, 1):
            item_id = str(self.item_ids[it["index"]])
            result.append({
                "rank": rank, "item_id": item_id, "score": round(it["score"], 6),
                "in_test_set": item_id in test,
                "because": because.get(it["index"], []),
            })
        return {"source": source, "history_size": int(len(hist)), "excluded_items": int(len(hist)),
                "items": result, "latency_ms": round((time.perf_counter() - t0) * 1000, 3)}

    def _run_self_check(self) -> None:
        if not config.MAHOUT_REFERENCE_RECS.exists():
            self.self_check = {"available": False, "reason": "recs_cco_llr.txt missing"}
            return
        rng = random.Random(42)
        users = set(rng.sample(sorted(self.history), config.SELF_CHECK_USERS))
        ref: dict[str, list[str]] = {}
        with open(config.MAHOUT_REFERENCE_RECS, encoding="utf-8") as f:
            for line in f:
                u, _, rest = line.rstrip("\n").partition("\t")
                if u in users:
                    ref[u] = [x.rsplit(":", 1)[0] for x in rest.split(",")][:10] if rest else []
        match = sum(1 for u in users
                    if {x["item_id"] for x in self.recommend(u, 10)["items"]} == set(ref.get(u, [])))
        self.self_check = {"available": True, "users": len(users), "top10_set_match": match,
                           "match_rate": round(match / len(users), 4), "seed": 42}

    def info(self) -> dict:
        if not self.loaded:
            return {"loaded": False, "missing": self.missing}
        return {
            "loaded": True, "run": config.MAHOUT_RUN, "engine": "Apache Mahout 14.1 (CCO + LLR)",
            "indicator_items": int(np.count_nonzero(np.diff(self.indptr))),
            "indicator_nnz": int(len(self.data)), "catalog_items_in_train": int(len(self.item_ids)),
            "history_users": len(self.history), "load_seconds": self.load_seconds,
            "self_check": self.self_check,
        }
