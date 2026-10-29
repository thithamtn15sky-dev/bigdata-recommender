from __future__ import annotations

import json

from app import config

PRIMARY_SPLIT = "per_user_time_based"
SECONDARY_SPLIT = "global_time_based"
MODEL_ORDER = ["Global Mean", "Bias-only", "Plain ALS", "Bias + ALS residual"]
MODEL_ROLES = {
    "Global Mean": "trivial baseline",
    "Bias-only": "strong baseline (non-personalized ranking)",
    "Plain ALS": "ALS (course requirement), base version",
    "Bias + ALS residual": "main ALS model for rating prediction",
}
IMPLICIT_SELECTED_RUN = "mọi tương tác = 1.0, alpha=40"


def _read(path):
    if not path.exists():
        raise FileNotFoundError(f"Missing artifact: {path.relative_to(config.PROJECT_ROOT)}")
    return json.loads(path.read_text(encoding="utf-8"))


class ModelService:
    def __init__(self) -> None:
        self.comparison = _read(config.MODEL_COMPARISON_JSON)
        self.implicit = _read(config.IMPLICIT_EXPERIMENT_JSON)
        meta_path = config.IMPLICIT_ALS_DIR / "meta.json"
        self.implicit_artifact = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else None

    def _split(self, key: str) -> dict:
        exp = self.comparison["experiments"][key]
        s = exp["split"]
        out = {
            "key": key,
            "strategy": s["strategy"],
            "is_primary": key == PRIMARY_SPLIT,
            "train_rows": s["train_rows"],
            "test_rows_raw": s["test_rows_raw"],
            "test_rows_evaluated": s["test_rows_evaluated"],
            "cold_start_rows_dropped": s["cold_start_rows_dropped"],
            "cold_start_users": s["cold_start_users"],
            "cold_start_items": s["cold_start_items"],
            "median_train_history_of_test_users": s["median_train_history_of_test_users"],
            "test_users": s["test_users"],
            "ranking_eval_users_sampled": s["ranking_eval_users_sampled"],
        }
        if "cutoff_date" in s:
            out["cutoff_date"] = s["cutoff_date"]
        else:
            out["ratio"] = s["ratio"]
        return out

    def rating(self) -> dict:
        splits = []
        for key in (PRIMARY_SPLIT, SECONDARY_SPLIT):
            models = self.comparison["experiments"][key]["models"]
            splits.append({
                "split": self._split(key),
                "models": [
                    {"model": name, "role": MODEL_ROLES[name],
                     "rmse": models[name]["rmse"], "mae": models[name]["mae"],
                     "training_seconds": models[name]["training_seconds"]}
                    for name in MODEL_ORDER
                ],
            })
        return {
            "objective": "rating_prediction",
            "metrics": ["rmse", "mae"],
            "primary_split": PRIMARY_SPLIT,
            "splits": splits,
            "notes": [
                "Implicit ALS is not included: its training target is not a star rating, "
                "so RMSE/MAE are not comparable.",
            ],
            "source": "results/model_comparison.json",
        }

    def ranking(self) -> dict:
        cfg = self.comparison["config"]
        k = cfg["K"]
        exp = self.comparison["experiments"][PRIMARY_SPLIT]
        explicit = []
        for name in MODEL_ORDER:
            r = exp["models"][name].get("ranking", {})
            if "precision_at_10" not in r:
                explicit.append({"model": name, "type": "explicit", "available": False,
                                 "note": r.get("note")})
                continue
            explicit.append({
                "model": name, "type": "explicit", "available": True,
                "precision_at_k": r["precision_at_10"], "recall_at_k": r["recall_at_10"],
                "catalog_coverage": r["catalog_coverage"], "total_hits": r["total_hits"],
                "distinct_items_recommended": r["distinct_items_recommended"],
                "users_evaluated": r["users_evaluated"],
            })

        runs = self.implicit["runs"]
        sel = runs[IMPLICIT_SELECTED_RUN]
        implicit_row = {
            "model": "Implicit ALS", "type": "implicit", "available": True,
            "variant": IMPLICIT_SELECTED_RUN,
            "precision_at_k": sel["precision_at_10"], "recall_at_k": sel["recall_at_10"],
            "catalog_coverage": sel["catalog_coverage"], "total_hits": sel["total_hits"],
            "distinct_items_recommended": (self.implicit_artifact or {}).get("reproduced_metrics", {})
                                          .get("distinct_items_recommended"),
            "users_evaluated": self.implicit["config"]["ranking_eval_users"],
            "params": (self.implicit_artifact or {}).get("params"),
        }
        return {
            "objective": "top_k_recommendation",
            "k": k,
            "relevant_threshold": cfg["relevant_threshold"],
            "n_candidates": cfg["n_candidates"],
            "split": self._split(PRIMARY_SPLIT),
            "implicit_als": implicit_row,
            "models": explicit + [implicit_row],
            "implicit_variants": [
                {"variant": label, "precision_at_k": v["precision_at_10"],
                 "recall_at_k": v["recall_at_10"], "catalog_coverage": v["catalog_coverage"],
                 "total_hits": v["total_hits"], "training_seconds": v["training_seconds"],
                 "selected": label == IMPLICIT_SELECTED_RUN}
                for label, v in runs.items()
            ],
            "artifact_check": (
                {"reproduced_metrics": self.implicit_artifact["reproduced_metrics"],
                 "matches_reported": (
                     self.implicit_artifact["reproduced_metrics"]["precision_at_10"] == sel["precision_at_10"]
                     and self.implicit_artifact["reproduced_metrics"]["recall_at_10"] == sel["recall_at_10"])}
                if self.implicit_artifact else None
            ),
            "notes": [
                "Implicit ALS is evaluated as a ranking-oriented extension, separate from "
                "explicit rating prediction.",
                "Absolute hit counts are small; read ranking metrics as a relative comparison.",
            ],
            "source": ["results/model_comparison.json", "results/implicit_experiment.json"],
        }

    def training(self) -> dict:
        cfg = self.comparison["config"]
        out = {"explicit": {}, "implicit": {}}
        for key in (PRIMARY_SPLIT, SECONDARY_SPLIT):
            models = self.comparison["experiments"][key]["models"]
            out["explicit"][key] = [
                {"model": n, "training_seconds": models[n]["training_seconds"]} for n in MODEL_ORDER
            ]
        out["implicit"]["variants"] = [
            {"variant": label, "training_seconds": v["training_seconds"],
             "selected": label == IMPLICIT_SELECTED_RUN}
            for label, v in self.implicit["runs"].items()
        ]
        out["params"] = {
            "explicit_als": cfg["als"],
            "bias": {"lambda_user": cfg["lambda_user"], "lambda_item": cfg["lambda_item"]},
            "implicit_als": (self.implicit_artifact or {}).get("params"),
        }
        out["split"] = {k: self._split(k) for k in (PRIMARY_SPLIT, SECONDARY_SPLIT)}
        out["implicit_artifact"] = (
            {k: self.implicit_artifact.get(k) for k in
             ("training_seconds", "total_seconds", "spark_version", "exported_at")}
            if self.implicit_artifact else None
        )
        return out
