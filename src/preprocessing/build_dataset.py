#!/usr/bin/env python3
import json
import sys
from pyspark.sql import SparkSession, Window, functions as F
from pyspark.sql.types import StructType, StructField, StringType, DoubleType, LongType

RAW_HDFS   = "hdfs://namenode:9000/data/raw/Cell_Phones_and_Accessories.csv"
OUT_DIR    = "hdfs://namenode:9000/data/recommender"
OUT_CSV    = f"{OUT_DIR}/Cell_Phones_5core_csv"
OUT_PARQ   = f"{OUT_DIR}/Cell_Phones_5core.parquet"
STATS_FILE = "/workspace/results/dataset_stats.json"

MIN_RATINGS = 5

RAW_SCHEMA = StructType([
    StructField("item_id",   StringType(), True),
    StructField("user_id",   StringType(), True),
    StructField("rating",    DoubleType(), True),
    StructField("timestamp", LongType(),   True),
])

def hr(title):
    print("\n" + "=" * 72)
    print(title)
    print("=" * 72)

def basic_stats(df, label):
    row = df.agg(
        F.count("*").alias("ratings"),
        F.countDistinct("user_id").alias("users"),
        F.countDistinct("item_id").alias("items"),
        F.avg("rating").alias("avg_rating"),
    ).collect()[0]
    print(f"  {label:<28} ratings={row['ratings']:>10,}  users={row['users']:>9,}  "
          f"items={row['items']:>8,}  avg={row['avg_rating']:.5f}")
    return {"ratings": row["ratings"], "users": row["users"],
            "items": row["items"], "avg_rating": float(row["avg_rating"])}

def main():
    spark = (SparkSession.builder
             .appName("build-dataset-dedup-then-5core")
             .config("spark.sql.shuffle.partitions", "64")
             .config("spark.sql.maxPlanStringLength", "2048")
             .getOrCreate())
    spark.sparkContext.setLogLevel("WARN")
    spark.sparkContext.setCheckpointDir("hdfs://namenode:9000/tmp/spark-checkpoint")
    stats = {}

    hr("[1] ĐỌC DATASET GỐC (không sửa file raw)")
    raw = spark.read.schema(RAW_SCHEMA).csv(RAW_HDFS).cache()
    n_raw = raw.count()
    print(f"  nguồn : {RAW_HDFS}")
    print(f"  số ratings TRƯỚC deduplicate : {n_raw:,}")
    stats["raw"] = basic_stats(raw, "raw")

    hr("[2] KHẢO SÁT TRÙNG LẶP")
    pair_dups = (raw.groupBy("user_id", "item_id").count()
                    .filter(F.col("count") > 1).cache())
    n_dup_pairs = pair_dups.count()
    n_dup_rows  = (pair_dups.agg(F.sum(F.col("count") - 1)).collect()[0][0]) or 0

    same_ts_conflict = (raw.groupBy("user_id", "item_id", "timestamp")
                           .agg(F.countDistinct("rating").alias("n_rating"),
                                F.min("rating").alias("min_r"),
                                F.max("rating").alias("max_r"))
                           .filter(F.col("n_rating") > 1).cache())
    n_same_ts_conflict = same_ts_conflict.count()

    pair_conflict = (raw.groupBy("user_id", "item_id")
                        .agg(F.countDistinct("rating").alias("n_rating"))
                        .filter(F.col("n_rating") > 1))
    n_pair_conflict = pair_conflict.count()

    print(f"  cặp (user,item) bị lặp              : {n_dup_pairs:,}")
    print(f"  số DÒNG dư thừa sẽ bị loại          : {n_dup_rows:,}")
    print(f"  cặp có rating khác nhau             : {n_pair_conflict:,}  (người dùng đánh giá lại)")
    print(f"  cùng (user,item,timestamp) mà rating khác nhau : {n_same_ts_conflict:,}")
    if n_same_ts_conflict:
        print("    -> đây là mâu thuẫn thật trong dữ liệu gốc, vài ví dụ:")
        for r in same_ts_conflict.limit(5).collect():
            print(f"       {r['user_id']} × {r['item_id']} @ {r['timestamp']}"
                  f"  rating {r['min_r']} … {r['max_r']}")
        print(f"    -> timestamp KHÔNG phân biệt được các bản ghi này.")
        print(f"       Áp dụng quy ước tất định cho dữ liệu mâu thuẫn: giữ rating CAO HƠN.")
    stats["duplicates"] = {
        "dup_pairs": n_dup_pairs,
        "dup_rows_removed": int(n_dup_rows),
        "pairs_with_conflicting_rating": n_pair_conflict,
        "same_timestamp_conflicting_rating": n_same_ts_conflict,
    }
    pair_dups.unpersist(); same_ts_conflict.unpersist()

    hr("[3] DEDUPLICATE — giữ bản ghi có timestamp mới nhất")
    w = (Window.partitionBy("user_id", "item_id")
               .orderBy(F.col("timestamp").desc(), F.col("rating").desc()))
    dedup = (raw.withColumn("_rn", F.row_number().over(w))
                .filter(F.col("_rn") == 1)
                .drop("_rn")
                .cache())
    n_dedup = dedup.count()
    print(f"  số ratings SAU deduplicate : {n_dedup:,}   (đã loại {n_raw - n_dedup:,} dòng)")
    stats["after_dedup"] = basic_stats(dedup, "sau dedup")
    raw.unpersist()

    hr(f"[4] ITERATIVE {MIN_RATINGS}-CORE — lặp đến khi số dòng không đổi")
    cur, n_cur, it = dedup, n_dedup, 0
    history = []
    while True:
        it += 1
        keep_u = (cur.groupBy("user_id").count()
                     .filter(F.col("count") >= MIN_RATINGS).select("user_id"))
        step = cur.join(keep_u, "user_id")
        keep_i = (step.groupBy("item_id").count()
                      .filter(F.col("count") >= MIN_RATINGS).select("item_id"))
        step = (step.join(keep_i, "item_id")
                    .select("item_id", "user_id", "rating", "timestamp"))

        step = step.checkpoint(eager=True)
        n_step = step.count()

        print(f"  vòng {it}: {n_cur:>10,} -> {n_step:>10,}  (loại {n_cur - n_step:,})")
        history.append({"iteration": it, "before": n_cur, "after": n_step})
        if n_step == n_cur:
            break
        if cur is not dedup:
            cur.unpersist()
        cur, n_cur = step, n_step
    final = cur
    print(f"  -> hội tụ sau {it} vòng")
    stats["iterations"] = history

    hr("[5] DATASET CUỐI CÙNG")
    uc = final.groupBy("user_id").count()
    ic = final.groupBy("item_id").count()
    u_stat = uc.agg(F.min("count").alias("mn"), F.max("count").alias("mx"),
                    F.avg("count").alias("av")).collect()[0]
    i_stat = ic.agg(F.min("count").alias("mn"), F.max("count").alias("mx"),
                    F.avg("count").alias("av")).collect()[0]
    base = basic_stats(final, "final")
    n_final, n_users, n_items = base["ratings"], base["users"], base["items"]
    sparsity = (1 - n_final / (n_users * n_items)) * 100

    print(f"\n  ratings                 : {n_final:,}")
    print(f"  users                   : {n_users:,}")
    print(f"  items                   : {n_items:,}")
    print(f"  ratings/user  min .. max: {u_stat['mn']} .. {u_stat['mx']}   (trung bình {u_stat['av']:.2f})")
    print(f"  ratings/item  min .. max: {i_stat['mn']} .. {i_stat['mx']}   (trung bình {i_stat['av']:.2f})")
    print(f"  độ thưa                 : {sparsity:.4f}%")

    ts = final.agg(F.min("timestamp").alias("mn"), F.max("timestamp").alias("mx")).collect()[0]
    print(f"  timestamp               : {ts['mn']} .. {ts['mx']}")

    hr("[6] EDA — PHÂN BỐ RATING TRÊN DATASET CUỐI CÙNG")
    dist = final.groupBy("rating").count().orderBy("rating").collect()
    rating_dist = {}
    for r in dist:
        pct = r["count"] / n_final * 100
        print(f"  {r['rating']:.1f} sao : {r['count']:>9,}  ({pct:5.2f}%)")
        rating_dist[str(r["rating"])] = {"count": r["count"], "pct": round(pct, 4)}
    avg = base["avg_rating"]
    print(f"\n  rating trung bình : {avg:.5f} / 5")

    stats["final"] = {
        "ratings": n_final, "users": n_users, "items": n_items,
        "avg_rating": avg, "sparsity_pct": round(sparsity, 4),
        "min_ratings_per_user": u_stat["mn"], "max_ratings_per_user": u_stat["mx"],
        "avg_ratings_per_user": round(float(u_stat["av"]), 4),
        "min_ratings_per_item": i_stat["mn"], "max_ratings_per_item": i_stat["mx"],
        "avg_ratings_per_item": round(float(i_stat["av"]), 4),
        "timestamp_min": ts["mn"], "timestamp_max": ts["mx"],
        "rating_distribution": rating_dist,
    }

    hr("[7] GHI KẾT QUẢ")
    (final.coalesce(1).write.mode("overwrite")
          .option("header", "true").csv(OUT_CSV))
    print(f"  CSV     -> {OUT_CSV}")
    (final.write.mode("overwrite").parquet(OUT_PARQ))
    print(f"  Parquet -> {OUT_PARQ}   (dùng cho ALS, đọc nhanh hơn CSV)")

    with open(STATS_FILE, "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)
    print(f"  Thống kê-> {STATS_FILE}")

    print("\n" + "=" * 72)
    print("HOÀN TẤT — thứ tự đã áp dụng: raw -> deduplicate -> iterative 5-core")
    print("=" * 72)
    spark.stop()
    return 0

if __name__ == "__main__":
    sys.exit(main())
