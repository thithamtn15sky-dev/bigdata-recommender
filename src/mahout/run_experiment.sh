#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."

for SIGNAL in all positive; do
  for K in 20 50 100; do
    RUN="per_user_val__${SIGNAL}_k${K}"
    if [ -f "results/mahout/runs/$RUN/metrics.json" ]; then echo "== bỏ qua $RUN (đã có)"; continue; fi
    make --no-print-directory mahout-cco  SPLIT=per_user_val SIGNAL=$SIGNAL K=$K | grep -E "RUN|CCO-LLR|ghi xong|tổng|DONE|FAILED|Exception"
    make --no-print-directory mahout-eval SPLIT=per_user_val SIGNAL=$SIGNAL K=$K
  done
done

BEST=$(python3 src/mahout/summarize.py --select)
SIGNAL=${BEST%%:*}; K=${BEST##*:}
echo "== cấu hình chọn trên validation: SIGNAL=$SIGNAL K=$K"

for SPLIT in per_user global; do
  make --no-print-directory mahout-cco  SPLIT=$SPLIT SIGNAL=$SIGNAL K=$K | grep -E "RUN|CCO-LLR|ghi xong|tổng|DONE|FAILED|Exception"
  make --no-print-directory mahout-eval SPLIT=$SPLIT SIGNAL=$SIGNAL K=$K
done

python3 src/mahout/summarize.py --signal "$SIGNAL" --k "$K"
