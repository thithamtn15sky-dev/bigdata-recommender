#!/usr/bin/env bash
set -euo pipefail
MAHOUT=/opt/mahout
SPARK=/opt/spark
JOB=/tmp/mahout_cco_job.scala

cat "$MAHOUT/bin/load-shell.scala" /workspace/src/mahout/cco_recommender.scala > "$JOB"
JARS=$(ls "$MAHOUT"/lib/*.jar | tr '\n' ',' | sed 's/,$//')

RUN="${RUN:-${SPLIT:-per_user_val}__${SIGNAL:-all}_k${K_INDICATOR:-50}}"
export RUN
LOG_DIR="/workspace/results/mahout/runs/$RUN"
mkdir -p "$LOG_DIR"

"$SPARK/bin/spark-shell" \
  --master spark://mahout-master:7077 \
  --name "Mahout CCO: $RUN" \
  --jars "$JARS" \
  --driver-memory 2g \
  --executor-memory 1500m \
  --total-executor-cores 4 \
  --conf spark.driver.host=mahout-driver \
  --conf spark.driver.bindAddress=0.0.0.0 \
  --conf spark.ui.showConsoleProgress=false \
  --conf spark.default.parallelism=16 \
  --conf spark.hadoop.dfs.replication=1 \
  --conf spark.serializer=org.apache.spark.serializer.KryoSerializer \
  --conf spark.kryo.registrator=org.apache.mahout.sparkbindings.io.MahoutKryoRegistrator \
  --conf spark.kryo.referenceTracking=false \
  --conf spark.kryoserializer.buffer=32k \
  --conf spark.kryoserializer.buffer.max=1g \
  --conf spark.io.compression.codec=lzf \
  --conf spark.driver.maxResultSize=1g \
  -i "$JOB" 2>&1 | tee "$LOG_DIR/train.log"
