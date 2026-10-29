#!/usr/bin/env python3
import argparse
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RUNS = os.path.join(ROOT, "results/mahout/runs")


def load(run: str, name: str):
    p = os.path.join(RUNS, run, name)
    return json.load(open(p)) if os.path.exists(p) else None


def grid():
    rows = []
    for d in sorted(glob.glob(os.path.join(RUNS, "per_user_val__*"))):
        run = os.path.basename(d)
        m = re.match(r"per_user_val__(all|positive)_k(\d+)$", run)
        met = load(run, "metrics.json")
        if not m or not met:
            continue
        c = met["models"]["cco_llr"]
        rows.append({"run": run, "signal": m.group(1), "k": int(m.group(2)),
                     "ndcg_at_10": c["ndcg_at_10"], "recall_at_10": c["recall_at_10"],
                     "precision_at_10": c["precision_at_10"], "map_at_10": c["map_at_10"],
                     "catalog_coverage_at_10": c["catalog_coverage_at_10"],
                     "cco_seconds": (load(run, "job_stats.json") or {}).get("cco_seconds")})
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--select", action="store_true")
    ap.add_argument("--signal")
    ap.add_argument("--k", type=int)
    a = ap.parse_args()
    rows = grid()
    if not rows:
        raise SystemExit("Chưa có run validation nào.")
    best = max(rows, key=lambda r: (r["ndcg_at_10"], r["recall_at_10"]))
    if a.select:
        print(f"{best['signal']}:{best['k']}")
        return

    final = {}
    for split in ("per_user", "global"):
        run = f"{split}__{a.signal}_k{a.k}"
        final[split] = {"run": run, "metrics": load(run, "metrics.json"), "job": load(run, "job_stats.json")}

    comp = json.load(open(os.path.join(ROOT, "results/model_comparison.json")))
    imp = json.load(open(os.path.join(ROOT, "results/implicit_experiment.json")))
    pu = comp["experiments"]["per_user_time_based"]["models"]
    mllib = {
        "note": "Kết quả CŨ (Spark MLlib), cùng split per_user và relevance >= 4 nhưng đo trên MẪU "
                "~20.000 user (seed 42) và chỉ có @10 — chỉ dùng làm tham chiếu, không so trực tiếp.",
        "models": {n: {k: pu[n]["ranking"].get(k) for k in ("precision_at_10", "recall_at_10", "catalog_coverage")}
                   for n in ("Bias-only", "Plain ALS", "Bias + ALS residual")},
    }
    mllib["models"]["Implicit ALS (alpha=40)"] = {
        k: imp["runs"]["mọi tương tác = 1.0, alpha=40"][k]
        for k in ("precision_at_10", "recall_at_10", "catalog_coverage")}

    summary = {"selection": {"criterion": "NDCG@10 of cco_llr on per_user_val (ties: Recall@10)",
                             "selected": {"signal": a.signal, "k": a.k},
                             "best_on_validation": best["run"], "grid": rows},
               "final": final, "mllib_reference": mllib}
    out = os.path.join(ROOT, "results/mahout/summary.json")
    json.dump(summary, open(out, "w"), indent=2, ensure_ascii=False)
    print(f"đã ghi {out}")


if __name__ == "__main__":
    main()
