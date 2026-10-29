SHELL := /bin/bash
DATASET      := Cell_Phones_5core.csv
HDFS_DIR     := /data/recommender
LOCAL_DATA   := /data/processed/$(DATASET)

.DEFAULT_GOAL := help

help:                ## hiện danh sách lệnh
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
	  awk 'BEGIN{FS=":.*?## "};{printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

build:               ## build image dùng chung (lần đầu mất vài phút)
	docker compose build namenode

up:                  ## khởi động toàn bộ cụm
	docker compose up -d
	@$(MAKE) --no-print-directory wait-hdfs
	@echo ""
	@echo "  HDFS NameNode UI : http://localhost:9870"
	@echo "  Spark Master UI  : http://localhost:8080"
	@echo "  Spark App UI     : http://localhost:4040  (khi có job đang chạy)"
	@echo ""
	@echo "  Bước tiếp theo:  make hdfs-put"

down:                ## dừng cụm (giữ nguyên dữ liệu HDFS)
	docker compose down

clean:               ## dừng cụm VÀ XOÁ dữ liệu HDFS
	docker compose down -v

ps:                  ## trạng thái các container
	docker compose ps

logs:                ## xem log (vd: make logs S=namenode)
	docker compose logs -f $(or $(S),)

shell:               ## mở bash trong container client
	docker compose exec client bash

wait-hdfs:           ## chờ HDFS thoát safe mode (vài chục giây sau khi bật cụm)
	@echo "==> chờ HDFS rời safe mode..."
	@docker compose exec -T client hdfs dfsadmin -safemode wait >/dev/null 2>&1 || true
	@echo "==> HDFS đã sẵn sàng ghi"

hdfs-init: wait-hdfs  ## tạo thư mục trên HDFS
	docker compose exec client hdfs dfs -mkdir -p $(HDFS_DIR)
	docker compose exec client hdfs dfs -ls /data

hdfs-put: hdfs-init  ## nạp dataset chính thức từ host lên HDFS
	@echo "==> đang nạp $(DATASET) lên HDFS (~44 MB)..."
	docker compose exec client hdfs dfs -put -f $(LOCAL_DATA) $(HDFS_DIR)/
	docker compose exec client hdfs dfs -ls -h $(HDFS_DIR)

hdfs-ls:             ## liệt kê dữ liệu trên HDFS
	docker compose exec client hdfs dfs -ls -h $(HDFS_DIR)

hdfs-report:         ## tình trạng HDFS (dung lượng, datanode)
	docker compose exec client hdfs dfsadmin -report | head -25

als:                 ## huấn luyện ALS + đánh giá RMSE/MAE/Precision@K/Recall@K
	docker compose exec client spark-submit --driver-memory 1400m /workspace/src/als/train_als.py

export-recommender:  ## xuất artifact Implicit ALS cho dashboard (data/artifacts/implicit_als)
	docker compose exec client spark-submit --driver-memory 1400m /workspace/src/als/export_recommender.py

preprocess:          ## dựng lại dataset: raw -> dedup -> 5-core
	docker compose exec client spark-submit --driver-memory 1400m /workspace/src/preprocessing/build_dataset.py

verify:              ## kiểm tra toàn bộ môi trường end-to-end
	docker compose exec client python3 /workspace/scripts/verify_env.py

pyspark:             ## mở PySpark shell nối vào cụm
	docker compose exec client pyspark

MAHOUT_COMPOSE := docker compose -f docker-compose.mahout.yml
MAHOUT_TARBALL_DIR ?= ../Claude/mahout-demo/docker
SPLIT  ?= per_user
SIGNAL ?= all
K      ?= 50
RUN    ?= $(SPLIT)__$(SIGNAL)_k$(K)

mahout-build:        ## build image mahout-demo:14.1 (cần apache-mahout-distribution-14.1.tar.gz)
	docker build -t mahout-demo:14.1 -f docker/mahout/Dockerfile $(MAHOUT_TARBALL_DIR)

mahout-up:           ## bật HDFS + client + cụm Mahout (không bật Spark 3.5 của cụm chính)
	docker compose up -d namenode datanode
	docker compose up -d --no-deps client
	@$(MAKE) --no-print-directory wait-hdfs
	$(MAHOUT_COMPOSE) up -d
	@echo "  Mahout Spark Master UI: http://localhost:8180"

mahout-down:         ## tắt cụm Mahout (giữ HDFS)
	$(MAHOUT_COMPOSE) down

mahout-splits:       ## tạo train/test (per_user, per_user_val, global) và nạp lên HDFS
	python3 src/mahout/prepare_splits.py
	docker compose exec -T client hdfs dfs -mkdir -p $(HDFS_DIR)/mahout/input
	docker compose exec -T client bash -c 'hdfs dfs -put -f /data/processed/mahout/* $(HDFS_DIR)/mahout/input/'

mahout-cco:          ## chạy CCO+LLR + 2 baseline (vd: make mahout-cco SPLIT=per_user SIGNAL=all K=50)
	$(MAHOUT_COMPOSE) exec -T -e SPLIT=$(SPLIT) -e SIGNAL=$(SIGNAL) -e K_INDICATOR=$(K) -e RUN=$(RUN) \
	  mahout-driver bash /workspace/src/mahout/run_cco.sh

mahout-eval:         ## kéo gợi ý từ HDFS về và tính chỉ số (cùng SPLIT/SIGNAL/K với mahout-cco)
	docker compose exec -T client bash -c 'mkdir -p /data/artifacts/mahout/$(RUN) && \
	  for m in cco_llr cooc_count popularity; do \
	    hdfs dfs -getmerge $(HDFS_DIR)/mahout/output/$(RUN)/recs_$$m /data/artifacts/mahout/$(RUN)/recs_$$m.txt 2>/dev/null; done; \
	  hdfs dfs -getmerge $(HDFS_DIR)/mahout/output/$(RUN)/indicator_llr /data/artifacts/mahout/$(RUN)/indicator_llr.txt; \
	  rm -f /data/artifacts/mahout/$(RUN)/.*.crc'
	python3 src/mahout/evaluate.py --split $(SPLIT) --run $(RUN)

mahout-experiment:   ## toàn bộ: chọn tham số trên validation, chạy split chính + global
	bash src/mahout/run_experiment.sh

.PHONY: help build up down clean ps logs shell wait-hdfs hdfs-init hdfs-put hdfs-ls hdfs-report verify als export-recommender preprocess pyspark \
	mahout-build mahout-up mahout-down mahout-splits mahout-cco mahout-eval mahout-experiment
