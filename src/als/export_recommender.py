#!/usr/bin/env python3
import builtins, functools, glob, json, os, shutil, time
import numpy as np
from pyspark.sql import SparkSession, Window, functions as F
from pyspark.ml.feature import IndexToString, StringIndexer
from pyspark.ml.recommendation import ALS
print = functools.partial(builtins.print, flush=True)

DATA    = "hdfs://namenode:9000/data/recommender/Cell_Phones_5core.parquet"
OUT_DIR = "/data/artifacts/implicit_als"
TEST_HDFS = "hdfs://namenode:9000/data/recommender/artifacts/implicit_als_test_ratings"
K, RELEVANT_FROM, N_CANDIDATES, RANK_EVAL_USERS = 10, 4.0, 50, 20000
ALS_PARAMS = dict(implicitPrefs=True, alpha=40.0, rank=10, maxIter=10,
                  regParam=0.1, seed=42)

spark = (SparkSession.builder.appName("export-implicit-als")
         .config("spark.sql.shuffle.partitions", "32")
         .config("spark.ui.showConsoleProgress", "false").getOrCreate())
spark.sparkContext.setLogLevel("ERROR")
t_start = time.time()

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
n_train, n_test = train.count(), test.count()

test_pairs = (IndexToString(inputCol="item_idx", outputCol="item_id", labels=ii.labels).transform(
              IndexToString(inputCol="user_idx", outputCol="user_id", labels=iu.labels).transform(
                  r.filter(F.col("is_test")).select("user_idx","item_idx")))
              .select("user_id","item_id"))
test_pairs.coalesce(1).write.mode("overwrite").option("header", True).csv(TEST_HDFS)
n_test_all = spark.read.option("header", True).csv(TEST_HDFS).count()
print(f"train={n_train:,}  test={n_test_all:,}  test sau khi loại cold-start={n_test:,}")

t0 = time.time()
model = ALS(userCol="user_idx", itemCol="item_idx", ratingCol="pref",
            coldStartStrategy="drop", **ALS_PARAMS).fit(train.withColumn("pref", F.lit(1.0)))
t_fit = time.time() - t0
print(f"huấn luyện xong trong {t_fit:.1f}s")

all_u = test.select("user_idx").distinct()
n_all = all_u.count()
eval_users = all_u.sample(False, min(1.0, RANK_EVAL_USERS/n_all), seed=42).cache()
seen = train.select("user_idx","item_idx")
relevant = (test.join(eval_users, "user_idx").filter(F.col("rating") >= RELEVANT_FROM)
                .select("user_idx","item_idx").distinct().cache())
rec = (model.recommendForUserSubset(eval_users, N_CANDIDATES)
            .select("user_idx", F.explode("recommendations").alias("x"))
            .select("user_idx", F.col("x.item_idx").alias("item_idx"),
                    F.col("x.rating").alias("score")))
w = Window.partitionBy("user_idx").orderBy(F.col("score").desc(), F.col("item_idx"))
topk = (rec.join(seen, ["user_idx","item_idx"], "left_anti")
           .withColumn("rk", F.row_number().over(w))
           .filter(F.col("rk") <= K).select("user_idx","item_idx")).cache()
hits = (topk.join(relevant, ["user_idx","item_idx"])
            .groupBy("user_idx").count().withColumnRenamed("count","n_hit"))
per_user = (relevant.groupBy("user_idx").count().withColumnRenamed("count","n_rel")
                    .join(hits, "user_idx", "left").fillna(0, subset=["n_hit"])
                    .withColumn("p", F.col("n_hit")/F.lit(K))
                    .withColumn("r", F.col("n_hit")/F.col("n_rel")))
a = per_user.agg(F.avg("p").alias("p"), F.avg("r").alias("r"),
                 F.sum("n_hit").alias("h"), F.count("*").alias("u")).collect()[0]
n_distinct = topk.select("item_idx").distinct().count()
reproduced = {
    f"precision_at_{K}": round(float(a["p"]), 6),
    f"recall_at_{K}": round(float(a["r"]), 6),
    "total_hits": int(a["h"]),
    "users_evaluated": int(a["u"]),
    "catalog_coverage": round(n_distinct / n_items, 4),
    "distinct_items_recommended": n_distinct,
}
print("chỉ số đo lại:", reproduced)

spark.catalog.clearCache()
os.makedirs(OUT_DIR, exist_ok=True)
u_labels, i_labels = iu.labels, ii.labels
tmp = f"{OUT_DIR}/_test_ratings_tmp"
shutil.rmtree(tmp, ignore_errors=True)
spark._jvm.org.apache.hadoop.fs.FileUtil.copy(
    spark._jvm.org.apache.hadoop.fs.Path(TEST_HDFS).getFileSystem(spark._jsc.hadoopConfiguration()),
    spark._jvm.org.apache.hadoop.fs.Path(TEST_HDFS),
    spark._jvm.java.io.File(tmp), False, spark._jsc.hadoopConfiguration())
shutil.move(glob.glob(f"{tmp}/part-*.csv")[0], f"{OUT_DIR}/test_ratings.csv")
shutil.rmtree(tmp, ignore_errors=True)

def dump_factors(factors_df, labels, name):
    rows = sorted(factors_df.collect(), key=lambda x: x["id"])
    np.save(f"{OUT_DIR}/{name}_factors.npy",
            np.array([x["features"] for x in rows], dtype=np.float32))
    with open(f"{OUT_DIR}/{name}_ids.json", "w") as f:
        json.dump([labels[x["id"]] for x in rows], f)
    return len(rows)

n_uf = dump_factors(model.userFactors, u_labels, "user")
n_if = dump_factors(model.itemFactors, i_labels, "item")

meta = {
    "model": "Implicit ALS (Spark MLlib)",
    "purpose": "Top-K recommendation demo; không dùng cho rating prediction",
    "params": ALS_PARAMS,
    "signal": "mọi tương tác trong train = 1.0",
    "split": {"strategy": "per-user time-based", "ratio": 0.8,
              "train_rows": n_train, "test_rows_raw": n_test_all,
              "test_rows_evaluated": n_test},
    "ranking_eval": {"K": K, "relevant_threshold": RELEVANT_FROM,
                     "n_candidates": N_CANDIDATES, "sampled_users": RANK_EVAL_USERS,
                     "sample_seed": 42},
    "reproduced_metrics": reproduced,
    "n_user_factors": n_uf,
    "n_item_factors": n_if,
    "training_seconds": round(t_fit, 1),
    "spark_version": spark.version,
    "exported_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    "total_seconds": round(time.time() - t_start, 1),
}
with open(f"{OUT_DIR}/meta.json", "w", encoding="utf-8") as f:
    json.dump(meta, f, ensure_ascii=False, indent=2)
print(f"đã lưu artifact vào {OUT_DIR}  ({meta['total_seconds']}s)")
spark.stop()
