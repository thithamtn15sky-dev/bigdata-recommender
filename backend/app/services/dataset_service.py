from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from app import config

USER_BUCKETS = [(5, 5), (6, 6), (7, 7), (8, 9), (10, 14), (15, 19), (20, 49), (50, 99), (100, None)]
ITEM_BUCKETS = [(5, 9), (10, 19), (20, 49), (50, 99), (100, 199), (200, 499), (500, 999), (1000, None)]


def _to_date(ts: int) -> str:
    return datetime.fromtimestamp(int(ts), tz=timezone.utc).strftime("%Y-%m-%d")


def _size(path) -> int | None:
    return path.stat().st_size if path.exists() else None


def _histogram(counts: np.ndarray, buckets: list[tuple[int, int | None]]) -> list[dict]:
    out = []
    for lo, hi in buckets:
        mask = counts >= lo if hi is None else (counts >= lo) & (counts <= hi)
        label = f"{lo}+" if hi is None else (str(lo) if lo == hi else f"{lo}–{hi}")
        out.append({"bucket": label, "min": lo, "max": hi, "count": int(mask.sum())})
    return out


@dataclass
class UserSummary:
    user_id: str
    n_ratings: int
    avg_rating: float


class DatasetService:
    def __init__(self) -> None:
        if not config.RATINGS_CSV.exists():
            raise FileNotFoundError(f"Missing artifact: {config.RATINGS_CSV}")
        if not config.DATASET_STATS_JSON.exists():
            raise FileNotFoundError(f"Missing artifact: {config.DATASET_STATS_JSON}")

        self.stats = json.loads(config.DATASET_STATS_JSON.read_text(encoding="utf-8"))

        df = pd.read_csv(
            config.RATINGS_CSV,
            dtype={"item_id": str, "user_id": str, "rating": np.float32, "timestamp": np.int64},
        )
        df = df.sort_values(["user_id", "timestamp", "item_id"], kind="stable").reset_index(drop=True)
        self.ratings = df

        users = df["user_id"].to_numpy()
        starts = np.flatnonzero(np.r_[True, users[1:] != users[:-1]])
        ends = np.r_[starts[1:], len(users)]
        self.user_ids: list[str] = users[starts].tolist()
        self.user_slice: dict[str, tuple[int, int]] = {
            u: (int(s), int(e)) for u, s, e in zip(self.user_ids, starts, ends)
        }
        n_per_user = ends - starts
        sums = np.add.reduceat(df["rating"].to_numpy(dtype=np.float64), starts)
        self.user_n = n_per_user
        self.user_avg = sums / n_per_user
        self._user_ids_lower = [u.lower() for u in self.user_ids]

        item_counts = df["item_id"].value_counts().to_numpy()
        self.ratings_per_user_hist = _histogram(n_per_user, USER_BUCKETS)
        self.ratings_per_item_hist = _histogram(item_counts, ITEM_BUCKETS)

        final = self.stats["final"]
        self.consistency = {
            "ratings_match": len(df) == final["ratings"],
            "users_match": len(self.user_ids) == final["users"],
            "items_match": int(df["item_id"].nunique()) == final["items"],
        }

    def overview(self) -> dict:
        f = self.stats["final"]
        return {
            "total_ratings": f["ratings"],
            "total_users": f["users"],
            "total_items": f["items"],
            "average_rating": round(f["avg_rating"], 4),
            "sparsity": f["sparsity_pct"],
            "date_min": _to_date(f["timestamp_min"]),
            "date_max": _to_date(f["timestamp_max"]),
            "source": "results/dataset_stats.json",
        }

    def stats_detail(self) -> dict:
        f = self.stats["final"]
        return {
            **self.overview(),
            "min_rating": min(float(k) for k in f["rating_distribution"]),
            "max_rating": max(float(k) for k in f["rating_distribution"]),
            "min_ratings_per_user": f["min_ratings_per_user"],
            "max_ratings_per_user": f["max_ratings_per_user"],
            "avg_ratings_per_user": f["avg_ratings_per_user"],
            "min_ratings_per_item": f["min_ratings_per_item"],
            "max_ratings_per_item": f["max_ratings_per_item"],
            "avg_ratings_per_item": f["avg_ratings_per_item"],
            "ratings_per_user_histogram": self.ratings_per_user_hist,
            "ratings_per_item_histogram": self.ratings_per_item_hist,
            "loaded_csv_consistency": self.consistency,
        }

    def rating_distribution(self) -> list[dict]:
        dist = self.stats["final"]["rating_distribution"]
        return [
            {"rating": int(float(k)), "count": v["count"], "pct": v["pct"]}
            for k, v in sorted(dist.items(), key=lambda kv: float(kv[0]))
        ]

    def pipeline(self) -> dict:
        s = self.stats
        iters = s["iterations"]
        return {
            "steps": [
                {
                    "key": "raw",
                    "name": "Raw Amazon ratings",
                    "input": None,
                    "output": s["raw"]["ratings"],
                    "purpose": "Ratings-only file of Amazon Reviews 2018 — Cell Phones and Accessories.",
                    "details": {"users": s["raw"]["users"], "items": s["raw"]["items"],
                                "avg_rating": round(s["raw"]["avg_rating"], 4),
                                "file": "data/raw/Cell_Phones_and_Accessories.csv",
                                "size_bytes": _size(config.RAW_RATINGS_CSV)},
                },
                {
                    "key": "dedup",
                    "name": "Deduplication",
                    "input": s["raw"]["ratings"],
                    "output": s["after_dedup"]["ratings"],
                    "purpose": "Each (user, item) pair keeps only its most recent record.",
                    "details": {"duplicate_pairs": s["duplicates"]["dup_pairs"],
                                "rows_removed": s["duplicates"]["dup_rows_removed"]},
                },
                {
                    "key": "conflict",
                    "name": "Conflict handling",
                    "input": s["duplicates"]["pairs_with_conflicting_rating"],
                    "output": s["duplicates"]["same_timestamp_conflicting_rating"],
                    "purpose": "Duplicated pairs with different ratings. When the timestamp is also identical, "
                               "a deterministic rule keeps the higher rating.",
                    "details": {"pairs_with_conflicting_rating": s["duplicates"]["pairs_with_conflicting_rating"],
                                "same_timestamp_conflicting_rating": s["duplicates"]["same_timestamp_conflicting_rating"]},
                },
                {
                    "key": "kcore",
                    "name": "Iterative 5-core",
                    "input": s["after_dedup"]["ratings"],
                    "output": s["final"]["ratings"],
                    "purpose": "Iterative 5-core ensures every retained user and item has at least 5 ratings.",
                    "details": {"iterations": len(iters),
                                "per_iteration": iters},
                },
                {
                    "key": "final",
                    "name": "Final dataset",
                    "input": s["final"]["ratings"],
                    "output": s["final"]["ratings"],
                    "purpose": "Official dataset used by every experiment.",
                    "details": {"users": s["final"]["users"], "items": s["final"]["items"],
                                "file": "data/processed/Cell_Phones_5core.csv",
                                "size_bytes": _size(config.RATINGS_CSV)},
                },
                {
                    "key": "hdfs",
                    "name": "HDFS Parquet",
                    "input": s["final"]["ratings"],
                    "output": s["final"]["ratings"],
                    "purpose": "Stored on HDFS as Parquet so Spark MLlib reads it directly.",
                    "details": {"path": config.HDFS_PARQUET_PATH},
                },
            ],
            "source": "results/dataset_stats.json",
        }

    def search_users(self, search: str | None, page: int, limit: int, sort: str) -> dict:
        if search:
            q = search.strip().lower()
            idx = [i for i, u in enumerate(self._user_ids_lower) if q in u]
        else:
            idx = list(range(len(self.user_ids)))
        if sort == "ratings":
            idx.sort(key=lambda i: (-int(self.user_n[i]), self.user_ids[i]))
        total = len(idx)
        chunk = idx[(page - 1) * limit: page * limit]
        return {
            "total": total,
            "page": page,
            "limit": limit,
            "items": [self._summary(i) for i in chunk],
        }

    def _summary(self, i: int) -> dict:
        return {
            "user_id": self.user_ids[i],
            "n_ratings": int(self.user_n[i]),
            "avg_rating": round(float(self.user_avg[i]), 4),
        }

    def has_user(self, user_id: str) -> bool:
        return user_id in self.user_slice

    def user_history(self, user_id: str) -> pd.DataFrame:
        s, e = self.user_slice[user_id]
        return self.ratings.iloc[s:e]

    def user_summary(self, user_id: str) -> dict:
        h = self.user_history(user_id)
        return {
            "user_id": user_id,
            "n_ratings": int(len(h)),
            "avg_rating": round(float(h["rating"].mean()), 4),
            "first_date": _to_date(h["timestamp"].min()),
            "last_date": _to_date(h["timestamp"].max()),
            "n_five_star": int((h["rating"] == 5).sum()),
        }


def to_date(ts: int) -> str:
    return _to_date(ts)
