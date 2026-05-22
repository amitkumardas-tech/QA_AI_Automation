#!/usr/bin/env bash
set -euo pipefail

export SETU_BASE_URL="${SETU_BASE_URL:-http://localhost:8002}"
export LOCUST_USERS="${LOCUST_USERS:-10}"
export LOCUST_SPAWN_RATE="${LOCUST_SPAWN_RATE:-1}"
export LOCUST_RUN_TIME="${LOCUST_RUN_TIME:-1m}"
export SLA_P95_MS="${SLA_P95_MS:-300}"
export SLA_ERROR_RATE_PERCENT="${SLA_ERROR_RATE_PERCENT:-1}"

mkdir -p reports

locust -f locustfile.py \
  --host "$SETU_BASE_URL" \
  --headless \
  -u "$LOCUST_USERS" \
  -r "$LOCUST_SPAWN_RATE" \
  --run-time "$LOCUST_RUN_TIME" \
  --csv reports/setu \
  --csv-full-history \
  --html reports/index.html
