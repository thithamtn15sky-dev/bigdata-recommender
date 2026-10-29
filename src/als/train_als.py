#!/usr/bin/env python3
import json
import sys
import time
from pyspark.sql import SparkSession, Window, functions as F
from pyspark.ml.feature import StringIndexer
from pyspark.ml.recommendation import ALS
from pyspark.ml.evaluation import RegressionEvaluator

DATA_PARQUET = "hdfs://namenode:9000/data/recommender/Cell_Phones_5core.parquet"
MODEL_DIR    = "hdfs://namenode:9000/models/als"
METRICS_FILE = "/workspace/results/als_metrics.json"

TRAIN_RATIO   = 0.8
K             = 10
N_CANDIDATES  = 60
RELEVANT_FROM = 4.0

ALS_PARAMS = dict(rank=3, maxIter=10, regParam=0.5, seed=42)


def hr(title):
    print("\n" + "=" * 72); print(title); print("=" * 72)


def main():
    t_start = time.time()
    spark = (SparkSession.builder
             .appName("als-recommender")
             .config("spark.sql.shuffle.partitions", "32")
             .config("spark.sql.maxPlanStringLength", "2048")
             .config("spark.ui.showConsoleProgress", "false")
             .getOrCreate())
    spark.sparkContext.setLogLevel("WARN")
    spark.sparkContext.setCheckpointDir("hdfs://namenode:9000/tmp/spark-checkpoint")
    results = {"params": {**ALS_PARAMS, "train_ratio": TRAIN_RATIO, "K": K,
                          "relevant_threshold": RELEVANT_FROM}}

    hr("[1] ĐỌC DỮ LIỆU TỪ HDFS (Parquet)")
    df = spark.read.parquet(DATA_PARQUET).cache()
    n_total = df.count()
    print(f"  nguồn   : {DATA_PARQUET}")
    print(f"  ratings : {n_total:,}")

    hr("[2] MÃ HOÁ ĐỊNH DANH — ALS chỉ nhận user/item dạng số")
    idx_u = StringIndexer(inputCol="user_id", outputCol="user_idx", handleInvalid="keep").fit(df)
    idx_i = StringIndexer(inputCol="item_id", outputCol="item_idx", handleInvalid="keep").fit(df)
    df = idx_i.transform(idx_u.transform(df)) \
              .select("user_idx", "item_idx", "rating", "timestamp",
                      "user_id", "item_id").cache()
    print(f"  users : {len(idx_u.labels):,}    items : {len(idx_i.labels):,}")

    hr("[3] CHIA TRAIN/TEST THEO THỜI GIAN (không dùng randomSplit)")
    cutoff = df.approxQuantile("timestamp", [TRAIN_RATIO], 0.0001)[0]
    train = df.filter(F.col("timestamp") <= cutoff).cache()
    test_raw = df.filter(F.col("timestamp") > cutoff).cache()
    n_train, n_test_raw = train.count(), test_raw.count()
    cut_date = time.strftime("%Y-%m-%d", time.gmtime(cutoff))
    print(f"  mốc cắt      : {int(cutoff)}  ({cut_date})")
    print(f"  train (<= mốc): {n_train:>9,}  ({n_train/n_total*100:.1f}%)")
    print(f"  test  (>  mốc): {n_test_raw:>9,}  ({n_test_raw/n_total*100:.1f}%)")

    train_users = train.select("user_idx").distinct()
    train_items = train.select("item_idx").distinct()
    test = (test_raw.join(train_users, "user_idx").join(train_items, "item_idx")).cache()
    n_test = test.count()
    print(f"\n  cold start bị loại khỏi test : {n_test_raw - n_test:,} "
          f"({(n_test_raw - n_test)/n_test_raw*100:.1f}% của test)")
    print(f"  test dùng để đánh giá        : {n_test:,}")
    print(f"  số user trong test           : {test.select('user_idx').distinct().count():,}")
    results["split"] = {
        "mode": "global time-based", "cutoff_timestamp": int(cutoff), "cutoff_date": cut_date,
        "train_rows": n_train, "test_rows_raw": n_test_raw,
        "test_rows_evaluated": n_test, "cold_start_dropped": n_test_raw - n_test,
    }

    hr("[4] HUẤN LUYỆN ALS")
    print(f"  tham số : {ALS_PARAMS}")
    als = ALS(userCol="user_idx", itemCol="item_idx", ratingCol="rating",
              coldStartStrategy="drop", nonnegative=False, **ALS_PARAMS)
    t0 = time.time()
    model = als.fit(train)
    t_fit = time.time() - t0
    print(f"  thời gian huấn luyện : {t_fit:.1f}s")
    results["training_seconds"] = round(t_fit, 1)

    hr("[5] ĐÁNH GIÁ SAI SỐ DỰ ĐOÁN")
    raw_pred = model.transform(test).cache()
    n_out_of_range = raw_pred.filter((F.col("prediction") < 1) |
                                     (F.col("prediction") > 5)).count()
    pred = raw_pred.withColumn(
        "prediction",
        F.least(F.greatest(F.col("prediction"), F.lit(1.0)), F.lit(5.0))).cache()
    n_pred = pred.count()
    print(f"  dự đoán nằm ngoài [1,5] đã cắt : {n_out_of_range:,} "
          f"({n_out_of_range/n_pred*100:.2f}%)")
    rmse = RegressionEvaluator(metricName="rmse", labelCol="rating",
                               predictionCol="prediction").evaluate(pred)
    mae = RegressionEvaluator(metricName="mae", labelCol="rating",
                              predictionCol="prediction").evaluate(pred)
    print(f"  số dự đoán chấm điểm : {n_pred:,}")
    print(f"  RMSE : {rmse:.4f}")
    print(f"  MAE  : {mae:.4f}")

    mu = train.agg(F.avg("rating")).collect()[0][0]
    base = pred.withColumn("prediction", F.lit(mu))
    rmse_b = RegressionEvaluator(metricName="rmse", labelCol="rating",
                                 predictionCol="prediction").evaluate(base)
    mae_b = RegressionEvaluator(metricName="mae", labelCol="rating",
                                predictionCol="prediction").evaluate(base)
    print(f"\n  Baseline (luôn đoán {mu:.4f}) : RMSE {rmse_b:.4f}  |  MAE {mae_b:.4f}")
    print(f"  ALS cải thiện                 : RMSE {(1-rmse/rmse_b)*100:+.1f}%  |  "
          f"MAE {(1-mae/mae_b)*100:+.1f}%")
    results["rating_prediction"] = {
        "rmse": round(rmse, 4), "mae": round(mae, 4),
        "predictions_clipped_out_of_range": n_out_of_range,
        "baseline_mean": round(mu, 4), "baseline_rmse": round(rmse_b, 4),
        "baseline_mae": round(mae_b, 4), "predictions_scored": n_pred,
    }

    hr(f"[6] TOP-{K} RECOMMENDATION + PRECISION@{K} / RECALL@{K}")
    relevant = (test.filter(F.col("rating") >= RELEVANT_FROM)
                    .select("user_idx", "item_idx").distinct().cache())
    eval_users = relevant.select("user_idx").distinct().cache()
    n_eval_users = eval_users.count()
    print(f"  người dùng có ít nhất 1 item đúng gu trong test : {n_eval_users:,}")

    t0 = time.time()
    raw_rec = model.recommendForUserSubset(eval_users, N_CANDIDATES)
    rec = (raw_rec.select("user_idx", F.explode("recommendations").alias("r"))
                  .select("user_idx", F.col("r.item_idx").alias("item_idx"),
                          F.col("r.rating").alias("score")))
    seen = train.select("user_idx", "item_idx")
    rec = rec.join(seen, ["user_idx", "item_idx"], "left_anti")
    w = Window.partitionBy("user_idx").orderBy(F.col("score").desc())
    topk = (rec.withColumn("rk", F.row_number().over(w))
               .filter(F.col("rk") <= K)
               .select("user_idx", "item_idx").checkpoint(eager=True))
    print(f"  thời gian sinh gợi ý : {time.time()-t0:.1f}s")

    hits = (topk.join(relevant, ["user_idx", "item_idx"])
                .groupBy("user_idx").count().withColumnRenamed("count", "n_hit"))
    n_rel = relevant.groupBy("user_idx").count().withColumnRenamed("count", "n_relevant")
    per_user = (n_rel.join(hits, "user_idx", "left").fillna(0, subset=["n_hit"])
                     .withColumn("precision", F.col("n_hit") / F.lit(K))
                     .withColumn("recall", F.col("n_hit") / F.col("n_relevant")))
    agg = per_user.agg(F.avg("precision").alias("p"), F.avg("recall").alias("r"),
                       F.sum("n_hit").alias("hits")).collect()[0]
    users_with_hit = per_user.filter(F.col("n_hit") > 0).count()

    print(f"\n  Precision@{K} : {agg['p']:.4f}")
    print(f"  Recall@{K}    : {agg['r']:.4f}")
    print(f"  tổng số lần trúng : {int(agg['hits']):,}")
    print(f"  người dùng được gợi ý trúng ít nhất 1 item : {users_with_hit:,} "
          f"/ {n_eval_users:,}  ({users_with_hit/n_eval_users*100:.2f}%)")
    results["topk"] = {
        "K": K, "candidates_generated": N_CANDIDATES,
        "users_evaluated": n_eval_users,
        f"precision_at_{K}": round(float(agg["p"]), 6),
        f"recall_at_{K}": round(float(agg["r"]), 6),
        "total_hits": int(agg["hits"]),
        "users_with_at_least_one_hit": users_with_hit,
    }

    hr("[7] LƯU KẾT QUẢ")
    model.write().overwrite().save(MODEL_DIR)
    print(f"  mô hình  -> {MODEL_DIR}")
    results["total_seconds"] = round(time.time() - t_start, 1)
    with open(METRICS_FILE, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"  chỉ số   -> {METRICS_FILE}")
    print(f"\n  tổng thời gian chạy : {results['total_seconds']:.1f}s")

    spark.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
