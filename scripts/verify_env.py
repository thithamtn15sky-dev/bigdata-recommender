#!/usr/bin/env python3
import sys
from pyspark.sql import SparkSession, functions as F

HDFS_PATH = "hdfs://namenode:9000/data/recommender/Cell_Phones_5core.csv"

def main() -> int:
    print("=" * 70)
    print("KIỂM TRA MÔI TRƯỜNG: Spark + HDFS")
    print("=" * 70)

    spark = (SparkSession.builder
             .appName("verify-env")
             .getOrCreate())
    sc = spark.sparkContext

    print(f"\n[1] Spark")
    print(f"    version   : {spark.version}")
    print(f"    master    : {sc.master}")

    print(f"\n[2] Đọc dữ liệu từ HDFS")
    print(f"    đường dẫn : {HDFS_PATH}")
    df = (spark.read
          .option("header", "true")
          .option("inferSchema", "true")
          .csv(HDFS_PATH))

    n = df.count()
    print(f"    số dòng   : {n:,}")
    n_exec = sc._jsc.sc().getExecutorMemoryStatus().size() - 1
    print(f"    executors : {n_exec} đang phục vụ job")
    print(f"    schema    : {[f'{f.name}:{f.dataType.simpleString()}' for f in df.schema.fields]}")

    print(f"\n[3] Thống kê nhanh (tính phân tán trên cụm)")
    stats = df.agg(
        F.countDistinct("user_id").alias("users"),
        F.countDistinct("item_id").alias("items"),
        F.avg("rating").alias("avg_rating"),
    ).collect()[0]
    print(f"    users      : {stats['users']:,}")
    print(f"    items      : {stats['items']:,}")
    print(f"    avg rating : {stats['avg_rating']:.5f}")

    print(f"\n[4] Phân bố rating")
    for row in df.groupBy("rating").count().orderBy("rating").collect():
        pct = row["count"] / n * 100
        print(f"    {row['rating']:.1f} : {row['count']:>9,}  ({pct:5.2f}%)")

    print("\n" + "=" * 70)
    print("MÔI TRƯỜNG HOẠT ĐỘNG ĐÚNG — sẵn sàng cho pipeline ALS")
    print("=" * 70)
    spark.stop()
    return 0

if __name__ == "__main__":
    sys.exit(main())
