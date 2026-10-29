#!/usr/bin/env python3
import json
import os
import sys
import time

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "data/processed/Cell_Phones_5core.csv")
OUT = os.path.join(ROOT, "data/processed/mahout")
STATS = os.path.join(ROOT, "results/mahout/splits.json")
SPARK_TEST = os.path.join(ROOT, "data/artifacts/implicit_als/test_ratings.csv")
COMPARISON = os.path.join(ROOT, "results/model_comparison.json")
RATIO = 0.8
EXPECTED = {"ratings": 1_109_521, "users": 154_813, "items": 47_607}


def per_user_split(df: pd.DataFrame, item_rank: pd.Series) -> pd.Series:
    tmp = df[["user_id", "timestamp"]].copy()
    tmp["item_idx"] = df["item_id"].map(item_rank).to_numpy()
    tmp = tmp.sort_values(["user_id", "timestamp", "item_idx"], kind="mergesort")
    rk = tmp.groupby("user_id").cumcount() + 1
    n = tmp.groupby("user_id")["timestamp"].transform("size")
    is_test = rk > np.floor(n * RATIO)
    return is_test.reindex(df.index)


def string_indexer_rank(items: pd.Series) -> pd.Series:
    freq = items.value_counts()
    order = sorted(freq.index, key=lambda s: (-freq[s], s))
    return pd.Series(np.arange(len(order)), index=order)


def describe(train: pd.DataFrame, test: pd.DataFrame) -> dict:
    warm = test["item_id"].isin(set(train["item_id"]))
    known_user = test["user_id"].isin(set(train["user_id"]))
    rel = test[warm & known_user & (test["rating"] >= 4)]
    return {
        "train_rows": int(len(train)),
        "test_rows": int(len(test)),
        "train_users": int(train["user_id"].nunique()),
        "train_items": int(train["item_id"].nunique()),
        "test_users": int(test["user_id"].nunique()),
        "test_rows_cold_item": int((~warm).sum()),
        "test_rows_cold_user": int((~known_user).sum()),
        "test_relevant_warm_rows": int(len(rel)),
        "eligible_users": int(rel["user_id"].nunique()),
    }


def write(name: str, train: pd.DataFrame, test: pd.DataFrame) -> None:
    d = os.path.join(OUT, name)
    os.makedirs(d, exist_ok=True)
    cols = ["user_id", "item_id", "rating", "timestamp"]
    for part, frame in (("train", train), ("test", test)):
        frame[cols].sort_values(["user_id", "timestamp", "item_id"]).to_csv(
            os.path.join(d, f"{part}.csv"), header=False, index=False)


def main() -> None:
    t0 = time.time()
    df = pd.read_csv(SRC, dtype={"item_id": str, "user_id": str, "rating": float, "timestamp": np.int64})
    checks = {
        "ratings": len(df), "users": df["user_id"].nunique(), "items": df["item_id"].nunique(),
        "missing_values": int(df.isna().sum().sum()),
        "rating_min": float(df["rating"].min()), "rating_max": float(df["rating"].max()),
        "duplicate_user_item_pairs": int(df.duplicated(["user_id", "item_id"]).sum()),
    }
    print("dataset:", checks)
    for k, v in EXPECTED.items():
        if checks[k] != v:
            sys.exit(f"Dataset khác thống kê tham chiếu: {k}={checks[k]} (mong đợi {v})")

    stats = {"source": "data/processed/Cell_Phones_5core.csv", "dataset_checks": checks,
             "schema": "user_id,item_id,rating,timestamp (no header)", "splits": {}}

    rank_all = string_indexer_rank(df["item_id"])
    is_test = per_user_split(df, rank_all)
    tr, te = df[~is_test], df[is_test]
    info = describe(tr, te)
    if os.path.exists(SPARK_TEST):
        spark_pairs = pd.read_csv(SPARK_TEST, dtype=str)
        same = set(zip(spark_pairs.user_id, spark_pairs.item_id)) == set(zip(te.user_id, te.item_id))
        info["matches_spark_mllib_split"] = bool(same)
        print("per_user test == Spark split:", same)
        if not same:
            sys.exit("Không tái tạo được split của MLlib — dừng để tránh so sánh sai.")
    else:
        info["matches_spark_mllib_split"] = None
    info["rule"] = "per user: sort (timestamp, item_idx); first floor(0.8*n) -> train"
    stats["splits"]["per_user"] = info
    write("per_user", tr, te)
    print("per_user:", info)

    tr = tr.reset_index(drop=True)
    is_val = per_user_split(tr, string_indexer_rank(tr["item_id"]))
    vtr, vte = tr[~is_val], tr[is_val]
    info = describe(vtr, vte)
    info["rule"] = "same per-user rule applied to per_user/train"
    stats["splits"]["per_user_val"] = info
    write("per_user_val", vtr, vte)
    print("per_user_val:", info)

    cutoff = json.load(open(COMPARISON))["experiments"]["global_time_based"]["split"]["cutoff_timestamp"]
    gtr, gte = df[df["timestamp"] <= cutoff], df[df["timestamp"] > cutoff]
    info = describe(gtr, gte)
    info["rule"] = f"timestamp <= {cutoff} -> train"
    info["cutoff_timestamp"] = int(cutoff)
    info["cutoff_date"] = time.strftime("%Y-%m-%d", time.gmtime(cutoff))
    stats["splits"]["global"] = info
    write("global", gtr, gte)
    print("global:", info)

    stats["seconds"] = round(time.time() - t0, 1)
    os.makedirs(os.path.dirname(STATS), exist_ok=True)
    json.dump(stats, open(STATS, "w"), indent=2, ensure_ascii=False)
    print(f"đã ghi {OUT} và {STATS}")


if __name__ == "__main__":
    main()
