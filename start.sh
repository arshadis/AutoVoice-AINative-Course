#!/usr/bin/env bash

set -e

: "${GAPGPT_API_KEY:?Missing API key}"
: "${HW3_DASHBOARD_PASSWORD:?Missing dashboard password}"

mkdir -p /data/audio /data/traces

cp -an /opt/hw3-evidence/audio/. /data/audio/
cp -an /opt/hw3-evidence/traces/. /data/traces/

ln -sfn /data/audio /app/audio
ln -sfn /data/traces /app/traces

python scheduler.py \
    --serve --seed-demo \
    --prompt-version v3 &

SCHEDULER_PID=$!

python -m streamlit run app.py \
    --server.address 0.0.0.0 \
    --server.port 8501 \
    --server.headless true &

APP_PID=$!

cleanup() {
    kill "$SCHEDULER_PID" "$APP_PID" 2>/dev/null || true
}

trap cleanup EXIT
trap 'exit 0' TERM INT

wait -n "$SCHEDULER_PID" "$APP_PID"
