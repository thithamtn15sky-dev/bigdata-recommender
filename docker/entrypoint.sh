#!/usr/bin/env bash
set -euo pipefail
ROLE="${1:-client}"

log() { echo "[entrypoint] $*"; }

case "$ROLE" in

  namenode)
    if [ ! -d "${HDFS_NAMENODE_DIR}/current" ]; then
      log "NameNode chưa được format -> format lần đầu"
      hdfs namenode -format -force -nonInteractive
    else
      log "NameNode đã có dữ liệu -> bỏ qua bước format"
    fi
    log "khởi động NameNode (UI: 9870, RPC: 9000)"
    exec hdfs namenode
    ;;

  datanode)
    log "khởi động DataNode (UI: 9864)"
    exec hdfs datanode
    ;;

  spark-master)
    log "khởi động Spark Master (UI: 8080, RPC: 7077)"
    exec "${SPARK_HOME}/bin/spark-class" org.apache.spark.deploy.master.Master \
         --host spark-master --port 7077 --webui-port 8080
    ;;

  spark-worker)
    log "khởi động Spark Worker -> ${SPARK_MASTER_URL:-spark://spark-master:7077}"
    exec "${SPARK_HOME}/bin/spark-class" org.apache.spark.deploy.worker.Worker \
         "${SPARK_MASTER_URL:-spark://spark-master:7077}" \
         --cores "${SPARK_WORKER_CORES:-4}" \
         --memory "${SPARK_WORKER_MEMORY:-4g}" \
         --webui-port 8081
    ;;

  client)
    log "container client đã sẵn sàng — dùng: docker compose exec client bash"
    exec sleep infinity
    ;;

  *)
    exec "$@"
    ;;
esac
