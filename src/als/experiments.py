#!/usr/bin/env python3
import builtins, functools, json, sys, time

print = functools.partial(builtins.print, flush=True)
from pyspark.sql import SparkSession, Window, functions as F
from pyspark.ml.feature import StringIndexer
from pyspark.ml.recommendation import ALS
from pyspark.ml.evaluation import RegressionEvaluator

DATA     = "hdfs://namenode:9000/data/recommender/Cell_Phones_5core.parquet"
OUT_JSON = "/workspace/results/model_comparison.json"

K              = 10
RELEVANT_FROM  = 4.0
N_CANDIDATES   = 50
RANK_EVAL_USERS = 20000
LAMBDA_ITEM    = 10.0
LAMBDA_USER    = 10.0
ALS_PARAMS     = dict(rank=3, maxIter=10, regParam=0.5, seed=42)

def _ev(metric, label="rating"):
    return RegressionEvaluator(metricName=metric, labelCol=label,
                               predictionCol="prediction")


def hr(t):  print("\n" + "=" * 78); print(t); print("=" * 78)
def sub(t): print("\n" + "-" * 78); print(t); print("-" * 78)

def clip(df):
    return df.withColumn("prediction",
                         F.least(F.greatest(F.col("prediction"), F.lit(1.0)), F.lit(5.0)))

def split_per_user(df, ratio=0.8):
    w_time = Window.partitionBy("user_idx").orderBy("timestamp", "item_idx")
    w_all  = Window.partitionBy("user_idx")
    r = (df.withColumn("rk", F.row_number().over(w_time))
           .withColumn("n",  F.count("*").over(w_all))
           .withColumn("is_test", F.col("rk") > F.floor(F.col("n") * ratio)))
    tr = r.filter(~F.col("is_test")).drop("rk", "n", "is_test")
    te = r.filter(F.col("is_test")).drop("rk", "n", "is_test")
    return tr, te, {"strategy": "per-user time-based", "ratio": ratio}

def split_global(df, ratio=0.8):
    cut = df.approxQuantile("timestamp", [ratio], 0.0001)[0]
    tr = df.filter(F.col("timestamp") <= cut)
    te = df.filter(F.col("timestamp") > cut)
    return tr, te, {"strategy": "global time-based", "ratio": ratio,
                    "cutoff_timestamp": int(cut),
                    "cutoff_date": time.strftime("%Y-%m-%d", time.gmtime(cut))}

def fit_bias(train):
    mu = train.agg(F.avg("rating")).collect()[0][0]
    b_i = (train.groupBy("item_idx")
                .agg(F.sum(F.col("rating") - F.lit(mu)).alias("s"), F.count("*").alias("c"))
                .withColumn("b_item", F.col("s") / (F.col("c") + F.lit(LAMBDA_ITEM)))
                .select("item_idx", "b_item"))
    b_u = (train.join(b_i, "item_idx", "left").fillna(0.0, subset=["b_item"])
                .groupBy("user_idx")
                .agg(F.sum(F.col("rating") - F.lit(mu) - F.col("b_item")).alias("s"),
                     F.count("*").alias("c"))
                .withColumn("b_user", F.col("s") / (F.col("c") + F.lit(LAMBDA_USER)))
                .select("user_idx", "b_user"))
    return mu, b_u.cache(), b_i.cache()

def add_baseline(df, mu, b_u, b_i):
    return (df.join(b_u, "user_idx", "left").join(b_i, "item_idx", "left")
              .fillna(0.0, subset=["b_user", "b_item"])
              .withColumn("baseline", F.lit(mu) + F.col("b_user") + F.col("b_item")))

def ranking_metrics(topk, test, n_items_total, label):
    relevant = (test.filter(F.col("rating") >= RELEVANT_FROM)
                    .select("user_idx", "item_idx").distinct().cache())
    n_rel_users = relevant.select("user_idx").distinct().count()
    if n_rel_users == 0:
        return {"note": "không có user nào đủ điều kiện"}
    hits = (topk.join(relevant, ["user_idx", "item_idx"])
                .groupBy("user_idx").count().withColumnRenamed("count", "n_hit"))
    per_user = (relevant.groupBy("user_idx").count().withColumnRenamed("count", "n_rel")
                        .join(hits, "user_idx", "left").fillna(0, subset=["n_hit"])
                        .withColumn("p", F.col("n_hit") / F.lit(K))
                        .withColumn("r", F.col("n_hit") / F.col("n_rel")))
    a = per_user.agg(F.avg("p").alias("p"), F.avg("r").alias("r"),
                     F.sum("n_hit").alias("h")).collect()[0]
    users_scored = topk.select("user_idx").distinct().count()
    items_used   = topk.select("item_idx").distinct().count()
    m = {f"precision_at_{K}": round(float(a["p"]), 6),
         f"recall_at_{K}":    round(float(a["r"]), 6),
         "total_hits": int(a["h"]),
         "users_evaluated": n_rel_users,
         "user_coverage": round(users_scored / n_rel_users, 4),
         "catalog_coverage": round(items_used / n_items_total, 4),
         "distinct_items_recommended": items_used}
    print(f"  [{label}] P@{K}={m[f'precision_at_{K}']:.6f}  R@{K}={m[f'recall_at_{K}']:.6f}  "
          f"hits={m['total_hits']:,}  catalog_cov={m['catalog_coverage']*100:.2f}%")
    relevant.unpersist()
    return m

def topk_from_scores(scored, train_seen):
    w = Window.partitionBy("user_idx").orderBy(F.col("score").desc(), F.col("item_idx"))
    return (scored.join(train_seen, ["user_idx", "item_idx"], "left_anti")
                  .withColumn("rk", F.row_number().over(w))
                  .filter(F.col("rk") <= K)
                  .select("user_idx", "item_idx"))

def explode_recs(rec):
    return (rec.select("user_idx", F.explode("recommendations").alias("x"))
               .select("user_idx", F.col("x.item_idx").alias("item_idx"),
                       F.col("x.rating").alias("score")))

def run_split(df, name, splitter, n_items_total, eval_users_df, do_ranking=True):
    sub(f"CÁCH CHIA: {name}")
    train, test_raw, meta = splitter(df)
    train = train.cache(); test_raw = test_raw.cache()
    n_tr, n_te_raw = train.count(), test_raw.count()

    tr_u = train.select("user_idx").distinct().cache()
    tr_i = train.select("item_idx").distinct().cache()
    test = test_raw.join(tr_u, "user_idx").join(tr_i, "item_idx").cache()
    n_te = test.count()

    cold_u = test_raw.select("user_idx").distinct().subtract(tr_u).count()
    cold_i = test_raw.select("item_idx").distinct().subtract(tr_i).count()
    hist = tr_u.join(test.select("user_idx").distinct(), "user_idx").join(
        train.groupBy("user_idx").count().withColumnRenamed("count", "n"), "user_idx")
    med_hist = hist.approxQuantile("n", [0.5], 0.01)[0] if hist.count() else 0

    print(f"  train={n_tr:,}  test(thô)={n_te_raw:,}  test(đánh giá được)={n_te:,}")
    print(f"  cold-start: {n_te_raw - n_te:,} dòng bị loại "
          f"({(n_te_raw-n_te)/max(n_te_raw,1)*100:.1f}%)  |  "
          f"user mới={cold_u:,}  item mới={cold_i:,}")
    print(f"  trung vị lịch sử train của user trong test: {med_hist:.0f} đánh giá")
    meta.update({"train_rows": n_tr, "test_rows_raw": n_te_raw,
                 "test_rows_evaluated": n_te, "cold_start_rows_dropped": n_te_raw - n_te,
                 "cold_start_users": cold_u, "cold_start_items": cold_i,
                 "median_train_history_of_test_users": med_hist,
                 "test_users": test.select("user_idx").distinct().count()})

    seen = train.select("user_idx", "item_idx")
    all_eval_users = test.select("user_idx").distinct()
    n_all_eval = all_eval_users.count()
    frac = min(1.0, RANK_EVAL_USERS / max(n_all_eval, 1))
    eval_users = (all_eval_users if frac >= 1.0
                  else all_eval_users.sample(False, frac, seed=42)).cache()
    n_eval_users = eval_users.count()
    print(f"  đo Top-{K} trên mẫu {n_eval_users:,} / {n_all_eval:,} người dùng test")
    meta["ranking_eval_users_sampled"] = n_eval_users
    meta["ranking_eval_users_total"] = n_all_eval
    test_rank = test.join(eval_users, "user_idx").cache()
    models = {}

    t0 = time.time()
    mu = train.agg(F.avg("rating")).collect()[0][0]
    p = clip(test.withColumn("prediction", F.lit(mu))).cache()
    models["Global Mean"] = {
        "rmse": round(_ev("rmse").evaluate(p), 4), "mae": round(_ev("mae").evaluate(p), 4),
        "training_seconds": round(time.time() - t0, 1), "mu": round(mu, 4),
        "ranking": {"note": "mọi sản phẩm cùng điểm nên không tạo được thứ hạng"}}
    print(f"\n  1. Global Mean         RMSE={models['Global Mean']['rmse']:.4f}  "
          f"MAE={models['Global Mean']['mae']:.4f}")
    p.unpersist()

    t0 = time.time()
    mu, b_u, b_i = fit_bias(train)
    p = clip(add_baseline(test, mu, b_u, b_i)
             .withColumn("prediction", F.col("baseline"))).cache()
    m2 = {"rmse": round(_ev("rmse").evaluate(p), 4), "mae": round(_ev("mae").evaluate(p), 4),
          "training_seconds": round(time.time() - t0, 1),
          "lambda_user": LAMBDA_USER, "lambda_item": LAMBDA_ITEM}
    print(f"  2. Bias-only           RMSE={m2['rmse']:.4f}  MAE={m2['mae']:.4f}")
    p.unpersist()
    if do_ranking:
        top_items = b_i.orderBy(F.col("b_item").desc()).limit(N_CANDIDATES).cache()
        scored = (eval_users.crossJoin(top_items)
                            .withColumnRenamed("b_item", "score"))
        m2["ranking"] = ranking_metrics(topk_from_scores(scored, seen), test_rank,
                                        n_items_total, "Bias-only")
        top_items.unpersist()
    models["Bias-only"] = m2

    t0 = time.time()
    als = ALS(userCol="user_idx", itemCol="item_idx", ratingCol="rating",
              coldStartStrategy="drop", **ALS_PARAMS)
    m_als = als.fit(train)
    t_fit = time.time() - t0
    p = clip(m_als.transform(test)).cache()
    m3 = {"rmse": round(_ev("rmse").evaluate(p), 4), "mae": round(_ev("mae").evaluate(p), 4),
          "training_seconds": round(t_fit, 1), **ALS_PARAMS}
    print(f"  3. Plain ALS           RMSE={m3['rmse']:.4f}  MAE={m3['mae']:.4f}  "
          f"({t_fit:.0f}s)")
    p.unpersist()
    if do_ranking:
        rec = explode_recs(m_als.recommendForUserSubset(eval_users, N_CANDIDATES))
        m3["ranking"] = ranking_metrics(topk_from_scores(rec, seen), test_rank,
                                        n_items_total, "Plain ALS")
    models["Plain ALS"] = m3

    t0 = time.time()
    tr_res = (add_baseline(train, mu, b_u, b_i)
              .withColumn("residual", F.col("rating") - F.col("baseline"))
              .select("user_idx", "item_idx", "residual"))
    als_r = ALS(userCol="user_idx", itemCol="item_idx", ratingCol="residual",
                coldStartStrategy="drop", **ALS_PARAMS)
    m_res = als_r.fit(tr_res)
    t_fit = time.time() - t0
    p = clip(add_baseline(test, mu, b_u, b_i)
             .transform(lambda d: m_res.transform(d))
             .withColumnRenamed("prediction", "res_pred")
             .withColumn("prediction", F.col("baseline") + F.col("res_pred"))).cache()
    m4 = {"rmse": round(_ev("rmse").evaluate(p), 4), "mae": round(_ev("mae").evaluate(p), 4),
          "training_seconds": round(t_fit, 1), **ALS_PARAMS,
          "lambda_user": LAMBDA_USER, "lambda_item": LAMBDA_ITEM}
    print(f"  4. Bias + ALS residual RMSE={m4['rmse']:.4f}  MAE={m4['mae']:.4f}  "
          f"({t_fit:.0f}s)")
    p.unpersist()
    if do_ranking:
        cand_als = explode_recs(m_res.recommendForUserSubset(eval_users, N_CANDIDATES)) \
                        .select("user_idx", "item_idx")
        cand_bias = eval_users.crossJoin(
            b_i.orderBy(F.col("b_item").desc()).limit(N_CANDIDATES).select("item_idx"))
        cand = cand_als.union(cand_bias).distinct()
        scored = (m_res.transform(cand)
                       .join(b_i, "item_idx", "left").fillna(0.0, subset=["b_item"])
                       .withColumn("score", F.col("b_item") + F.col("prediction"))
                       .select("user_idx", "item_idx", "score"))
        m4["ranking"] = ranking_metrics(topk_from_scores(scored, seen), test_rank,
                                        n_items_total, "Bias+ALS")
    models["Bias + ALS residual"] = m4

    b_u.unpersist(); b_i.unpersist(); train.unpersist()
    test.unpersist(); test_rank.unpersist(); eval_users.unpersist()
    return {"split": meta, "models": models}


def main():
    spark = (SparkSession.builder.appName("model-comparison")
             .config("spark.sql.shuffle.partitions", "32")
             .config("spark.sql.maxPlanStringLength", "2048")
             .config("spark.ui.showConsoleProgress", "false").getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")
    spark.sparkContext.setCheckpointDir("hdfs://namenode:9000/tmp/spark-checkpoint")

    hr("NẠP DỮ LIỆU")
    df = spark.read.parquet(DATA)
    iu = StringIndexer(inputCol="user_id", outputCol="user_idx").fit(df)
    ii = StringIndexer(inputCol="item_id", outputCol="item_idx").fit(df)
    df = ii.transform(iu.transform(df)).select(
        "user_idx", "item_idx", "rating", "timestamp").cache()
    n_total, n_items = df.count(), len(ii.labels)
    print(f"  ratings={n_total:,}  users={len(iu.labels):,}  items={n_items:,}")

    out = {"dataset": {"ratings": n_total, "users": len(iu.labels), "items": n_items},
           "config": {"K": K, "relevant_threshold": RELEVANT_FROM,
                      "n_candidates": N_CANDIDATES, "als": ALS_PARAMS,
                      "lambda_user": LAMBDA_USER, "lambda_item": LAMBDA_ITEM},
           "experiments": {}}

    hr("KẾT QUẢ CHÍNH — per-user time-based split")
    out["experiments"]["per_user_time_based"] = run_split(
        df, "per-user time-based (chính)", split_per_user, n_items, None, do_ranking=True)

    hr("THÍ NGHIỆM PHỤ — global time-based split (phân tích cold-start)")
    out["experiments"]["global_time_based"] = run_split(
        df, "global time-based (phụ)", split_global, n_items, None, do_ranking=True)

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"\n  đã lưu: {OUT_JSON}")
    spark.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
