from __future__ import annotations

import csv
import json
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import yaml

from app import config

MODEL_LABELS = {
    "cco_llr": ("CCO-LLR", "mahout"),
    "cooc_count": ("Co-occurrence đếm thô", "baseline"),
    "popularity": ("Popularity", "baseline"),
}
METRIC_KEYS = ["precision_at_5", "precision_at_10", "recall_at_5", "recall_at_10", "map_at_10",
               "ndcg_at_10", "user_coverage", "catalog_coverage_at_10", "distinct_items_at_10",
               "eligible_users", "hits_at_10"]
DEFINITIONS = {
    "eligible_user": "User có trong train và có ≥ 1 tương tác test với rating ≥ 4 trên sản phẩm có trong train.",
    "precision_at_k": "Trung bình trên user hợp lệ của (số sản phẩm phù hợp trong K gợi ý đầu) / K.",
    "recall_at_k": "Trung bình trên user hợp lệ của (số sản phẩm phù hợp trong K gợi ý đầu) / (số sản phẩm phù hợp của user).",
    "ndcg_at_k": "DCG/IDCG với lợi ích nhị phân, chiết khấu log2(vị trí + 1).",
    "user_coverage": "(# user hợp lệ nhận được ≥ 1 gợi ý) / (# user hợp lệ).",
    "catalog_coverage": "(# sản phẩm khác nhau xuất hiện trong top-K của mọi user hợp lệ) / 47.607 sản phẩm của dataset.",
}
NOW = lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")


def _json(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _models(metrics: dict | None) -> list[dict]:
    if not metrics:
        return []
    out = []
    for key, (label, kind) in MODEL_LABELS.items():
        m = metrics["models"].get(key)
        if m:
            out.append({"name": key, "label": label, "kind": kind, **{k: m.get(k) for k in METRIC_KEYS}})
    return out


def quality() -> dict:
    summary = _json(config.MAHOUT_SUMMARY_JSON)
    if summary is None:
        raise FileNotFoundError(f"Missing artifact: {config.MAHOUT_SUMMARY_JSON.relative_to(config.PROJECT_ROOT)}")
    runs = config.MAHOUT_RESULTS_DIR / "runs"
    sel = summary["selection"]["selected"]
    primary = _json(runs / f"per_user__{sel['signal']}_k{sel['k']}" / "metrics.json")
    glob_ = _json(runs / f"global__{sel['signal']}_k{sel['k']}" / "metrics.json")
    splits = (_json(config.MAHOUT_SPLITS_JSON) or {}).get("splits", {})
    return {
        "primary_split": {"name": "per_user", "rule": splits.get("per_user", {}).get("rule"),
                          "eligible_users": primary["models"]["cco_llr"]["eligible_users"] if primary else None,
                          "chosen_before_running": True},
        "models": _models(primary),
        "selection": {k: summary["selection"][k] for k in ("criterion", "selected", "best_on_validation")},
        "validation_grid": summary["selection"]["grid"],
        "robustness_global": {"rule": splits.get("global", {}).get("rule"),
                              "eligible_users": glob_["models"]["cco_llr"]["eligible_users"] if glob_ else None,
                              "models": _models(glob_)},
        "definitions": DEFINITIONS,
        "not_applicable": {"rmse_mae": "CCO-LLR chỉ xếp hạng; điểm là tổng LLR, không phải số sao dự đoán."},
        "mllib_reference": summary.get("mllib_reference"),
        "source": ["results/mahout/summary.json", "results/mahout/runs/*/metrics.json"],
    }


def runs() -> list[dict]:
    out = []
    for d in sorted((config.MAHOUT_RESULTS_DIR / "runs").glob("*")):
        js = _json(d / "job_stats.json")
        if not js:
            continue
        out.append({
            "run": d.name, "split": js.get("split"), "signal": js.get("signal"), "k": js.get("k_indicator"),
            "total_seconds": js.get("total_seconds"), "cco_seconds": js.get("cco_seconds"),
            "executors": js.get("executors"), "app_id": js.get("app_id"), "master": js.get("master"),
            "finished_at": datetime.fromtimestamp((d / "job_stats.json").stat().st_mtime, timezone.utc)
                                   .isoformat(timespec="seconds"),
            "has_metrics": (d / "metrics.json").exists(),
        })
    return out


def hdfs_live() -> dict:
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(config.NAMENODE_JMX, timeout=1) as r:
            bean = json.loads(r.read())["beans"][0]
        return {"reachable": True, "measured_at": NOW(), "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                "state": bean.get("FSState"), "live_datanodes": bean.get("NumLiveDataNodes"),
                "dead_datanodes": bean.get("NumDeadDataNodes"), "files_total": bean.get("FilesTotal"),
                "blocks_total": bean.get("BlocksTotal"), "capacity_total": bean.get("CapacityTotal"),
                "capacity_used": bean.get("CapacityUsed")}
    except Exception as e:
        return {"reachable": False, "measured_at": NOW(), "error": f"{type(e).__name__}: {e}"}


def resource_samples() -> dict:
    p = config.MAHOUT_DOCKER_STATS
    if not p.exists():
        return {"available": False}
    peak: dict[str, float] = {}
    first = last = None
    for row in csv.reader(p.open()):
        if len(row) < 4:
            continue
        used = row[3].split("/")[0].strip()
        mib = float(used[:-3]) * (1024 if used.endswith("GiB") else 1) if used[-3:] in ("GiB", "MiB") else 0.0
        peak[row[1]] = max(peak.get(row[1], 0.0), mib)
        first = first or row[0]
        last = row[0]
    return {"available": True, "note": "đo bằng docker stats trong lúc chạy thí nghiệm, không phải số trực tiếp",
            "window": [first, last], "peak_mib": {k: round(v) for k, v in sorted(peak.items())},
            "source": "results/mahout/docker_stats.csv"}


def mahout_cluster() -> list[dict]:
    if not config.DOCKER_COMPOSE_MAHOUT_YML.exists():
        return []
    doc = yaml.safe_load(config.DOCKER_COMPOSE_MAHOUT_YML.read_text())
    return [{"service": n, "container": s.get("container_name"), "mem_limit": s.get("mem_limit"),
             "ports": s.get("ports", [])} for n, s in (doc.get("services") or {}).items()]
