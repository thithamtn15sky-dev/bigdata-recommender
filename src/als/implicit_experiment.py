#!/usr/bin/env python3
import builtins, functools, json, time
from pyspark.sql import SparkSession, Window, functions as F
from pyspark.ml.feature import StringIndexer
from pyspark.ml.recommendation import ALS
print = functools.partial(builtins.print, flush=True)

DATA     = "hdfs://namenode:9000/data/recommender/Cell_Phones_5core.parquet"
OUT_JSON = "/workspace/results/implicit_experiment.json"
K, RELEVANT_FROM, N_CANDIDATES, RANK_EVAL_USERS = 10, 4.0, 50, 20000

spark = (SparkSession.builder.appName("implicit-als")
         .config("spark.sql.shuffle.partitions", "32")
         .config("spark.ui.showConsoleProgress", "false").getOrCreate())
spark.sparkContext.setLogLevel("ERROR")

df = spark.read.parquet(DATA)
iu = StringIndexer(inputCol="user_id", outputCol="user_idx").fit(df)
ii = StringIndexer(inputCol="item_id", outputCol="item_idx").fit(df)
df = ii.transform(iu.transform(df)).select("user_idx","item_idx","rating","timestamp").cache()
n_items = len(ii.labels)

w_t = Window.partitionBy("user_idx").orderBy("timestamp","item_idx")
w_a = Window.partitionBy("user_idx")
r = (df.withColumn("rk", F.row_number().over(w_t))
       .withColumn("n", F.count("*").over(w_a))
       .withColumn("is_test", F.col("rk") > F.floor(F.col("n")*0.8)))
train = r.filter(~F.col("is_test")).drop("rk","n","is_test").cache()
test  = (r.filter(F.col("is_test")).drop("rk","n","is_test")
          .join(train.select("item_idx").distinct(), "item_idx")).cache()
print(f"train={train.count():,}  test={test.count():,}")

all_u = test.select("user_idx").distinct()
n_all = all_u.count()
eval_users = all_u.sample(False, min(1.0, RANK_EVAL_USERS/n_all), seed=42).cache()
test_rank = test.join(eval_users, "user_idx").cache()
seen = train.select("user_idx","item_idx")
relevant = (test_rank.filter(F.col("rating") >= RELEVANT_FROM)
                     .select("user_idx","item_idx").distinct().cache())
n_rel_users = relevant.select("user_idx").distinct().count()
print(f"đo trên mẫu {eval_users.count():,}/{n_all:,} user — "
      f"{n_rel_users:,} user có item đúng gu trong test")

results = {"config": {"K": K, "relevant_threshold": RELEVANT_FROM,
                      "split": "per-user time-based 80/20",
                      "ranking_eval_users": n_rel_users}, "runs": {}}

def evaluate(model, label, t_fit):
    rec = (model.recommendForUserSubset(eval_users, N_CANDIDATES)
                .select("user_idx", F.explode("recommendations").alias("x"))
                .select("user_idx", F.col("x.item_idx").alias("item_idx"),
                        F.col("x.rating").alias("score")))
    w = Window.partitionBy("user_idx").orderBy(F.col("score").desc(), F.col("item_idx"))
    topk = (rec.join(seen, ["user_idx","item_idx"], "left_anti")
               .withColumn("rk", F.row_number().over(w))
               .filter(F.col("rk") <= K).select("user_idx","item_idx"))
    hits = (topk.join(relevant, ["user_idx","item_idx"])
                .groupBy("user_idx").count().withColumnRenamed("count","n_hit"))
    per_user = (relevant.groupBy("user_idx").count().withColumnRenamed("count","n_rel")
                        .join(hits, "user_idx", "left").fillna(0, subset=["n_hit"])
                        .withColumn("p", F.col("n_hit")/F.lit(K))
                        .withColumn("r", F.col("n_hit")/F.col("n_rel")))
    a = per_user.agg(F.avg("p").alias("p"), F.avg("r").alias("r"),
                     F.sum("n_hit").alias("h")).collect()[0]
    cov = topk.select("item_idx").distinct().count()/n_items
    m = {f"precision_at_{K}": round(float(a["p"]),6), f"recall_at_{K}": round(float(a["r"]),6),
         "total_hits": int(a["h"]), "catalog_coverage": round(cov,4),
         "training_seconds": round(t_fit,1)}
    print(f"  {label:<34} P@{K}={m[f'precision_at_{K}']:.6f}  "
          f"R@{K}={m[f'recall_at_{K}']:.6f}  hits={m['total_hits']:,}  "
          f"cat.cov={cov*100:.2f}%  ({t_fit:.0f}s)")
    return m

print("\nALS implicit — thử vài cách định nghĩa tín hiệu và mức alpha:")
variants = [
    ("mọi tương tác = 1.0, alpha=1",  F.lit(1.0), 1.0),
    ("mọi tương tác = 1.0, alpha=40", F.lit(1.0), 40.0),
    ("dùng rating làm confidence, alpha=1", F.col("rating"), 1.0),
    ("chỉ rating >= 4 = 1.0, alpha=40", None, 40.0),
]
for label, expr, alpha in variants:
    tr = (train.filter(F.col("rating") >= 4.0).withColumn("pref", F.lit(1.0))
          if expr is None else train.withColumn("pref", expr))
    t0 = time.time()
    m = ALS(userCol="user_idx", itemCol="item_idx", ratingCol="pref",
            implicitPrefs=True, alpha=alpha, rank=10, maxIter=10, regParam=0.1,
            seed=42, coldStartStrategy="drop").fit(tr)
    results["runs"][label] = evaluate(m, label, time.time()-t0)

with open(OUT_JSON, "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=2)
print(f"\nđã lưu: {OUT_JSON}")
spark.stop()
