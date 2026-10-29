#!/usr/bin/env python3
import argparse
import glob
import json
import math
import os
import time

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
N_CATALOG = 47_607
KS = (5, 10)


def load_recs(path: str) -> dict:
    recs = {}
    files = sorted(glob.glob(os.path.join(path, "part-*"))) if os.path.isdir(path) else [path]
    for f in files:
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                user, _, rest = line.rstrip("\n").partition("\t")
                recs[user] = [x.rsplit(":", 1)[0] for x in rest.split(",")] if rest else []
    return recs


def evaluate(recs: dict, rel: dict, seen: dict, n_train_items: int) -> dict:
    users = list(rel)
    out = {"eligible_users": len(users),
           "users_with_recs": sum(1 for u in users if recs.get(u)),
           "relevant_interactions": sum(len(v) for v in rel.values())}
    out["user_coverage"] = round(out["users_with_recs"] / len(users), 6)
    leak = sum(1 for u, lst in recs.items() for i in lst if i in seen.get(u, ()))
    out["leakage_recs_in_train"] = leak
    for k in KS:
        p = r = ap = ndcg = 0.0
        hits = 0
        items = set()
        for u in users:
            lst = recs.get(u, [])[:k]
            items.update(lst)
            R = rel[u]
            h = 0
            ap_sum = dcg = 0.0
            for pos, i in enumerate(lst, 1):
                if i in R:
                    h += 1
                    ap_sum += h / pos
                    dcg += 1 / math.log2(pos + 1)
            hits += h
            p += h / k
            r += h / len(R)
            m = min(len(R), k)
            ap += ap_sum / m
            ndcg += dcg / sum(1 / math.log2(j + 1) for j in range(1, m + 1))
        n = len(users)
        out[f"precision_at_{k}"] = round(p / n, 6)
        out[f"recall_at_{k}"] = round(r / n, 6)
        out[f"map_at_{k}"] = round(ap / n, 6)
        out[f"ndcg_at_{k}"] = round(ndcg / n, 6)
        out[f"hits_at_{k}"] = hits
        out[f"distinct_items_at_{k}"] = len(items)
        out[f"catalog_coverage_at_{k}"] = round(len(items) / N_CATALOG, 6)
        out[f"catalog_coverage_train_items_at_{k}"] = round(len(items) / n_train_items, 6)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", required=True)
    ap.add_argument("--run", required=True)
    a = ap.parse_args()
    t0 = time.time()
    cols = ["user_id", "item_id", "rating", "timestamp"]
    d = os.path.join(ROOT, "data/processed/mahout", a.split)
    train = pd.read_csv(os.path.join(d, "train.csv"), names=cols, dtype={"user_id": str, "item_id": str})
    test = pd.read_csv(os.path.join(d, "test.csv"), names=cols, dtype={"user_id": str, "item_id": str})

    warm_items = set(train["item_id"])
    train_users = set(train["user_id"])
    t = test[test["item_id"].isin(warm_items) & test["user_id"].isin(train_users) & (test["rating"] >= 4)]
    rel = t.groupby("user_id")["item_id"].apply(set).to_dict()
    seen = train.groupby("user_id")["item_id"].apply(set).to_dict()

    res = {"split": a.split, "run": a.run, "relevance": "rating >= 4", "ks": list(KS),
           "test_rows": int(len(test)), "test_users": int(test["user_id"].nunique()),
           "test_rows_excluded_cold_item": int((~test["item_id"].isin(warm_items)).sum()),
           "test_rows_excluded_cold_user": int((~test["user_id"].isin(train_users)).sum()),
           "catalog_items": N_CATALOG, "train_items": len(warm_items), "models": {}}
    run_dir = os.path.join(ROOT, "data/artifacts/mahout", a.run)
    for path in sorted(glob.glob(os.path.join(run_dir, "recs_*"))):
        name = os.path.basename(path).replace("recs_", "").replace(".txt", "")
        m = evaluate(load_recs(path), rel, seen, len(warm_items))
        res["models"][name] = m
        print(f"{name:<12} P@5={m['precision_at_5']:.6f} P@10={m['precision_at_10']:.6f} "
              f"R@10={m['recall_at_10']:.6f} MAP@10={m['map_at_10']:.6f} NDCG@10={m['ndcg_at_10']:.6f} "
              f"userCov={m['user_coverage']:.4f} catCov@10={m['catalog_coverage_at_10']:.4f} leak={m['leakage_recs_in_train']}")
    res["eval_seconds"] = round(time.time() - t0, 1)
    out = os.path.join(ROOT, "results/mahout/runs", a.run, "metrics.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(res, open(out, "w"), indent=2, ensure_ascii=False)
    print(f"eligible users: {len(rel):,} — đã ghi {out}")


if __name__ == "__main__":
    main()
