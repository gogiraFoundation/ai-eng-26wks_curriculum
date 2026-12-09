#!/usr/bin/env bash
# Health + tiny ingest + search against the week 5 API (port 8001).
set -euo pipefail

BASE_URL="${BASE_URL:-http://127.0.0.1:8001}"
TIMEOUT_SECS="${TIMEOUT_SECS:-120}"

echo "Waiting for ${BASE_URL}/health ..."
deadline=$((SECONDS + TIMEOUT_SECS))
until curl -sf "${BASE_URL}/health" >/dev/null 2>&1; do
  if (( SECONDS >= deadline )); then
    echo "Error: search API not healthy at ${BASE_URL}." >&2
    echo "Start it with: bash scripts/week05/run-search-api.sh" >&2
    exit 1
  fi
  sleep 1
done

echo "Ingesting one doc..."
curl -sf -X POST "${BASE_URL}/ingest" \
  -H 'Content-Type: application/json' \
  -d '{"docs":[{"doc_id":"smoke-1","content":"Amazon S3 Vectors store embeddings for cheap ANN search.","category":"smoke","source_key":"smoke","chunk_index":0}]}' \
  >/dev/null

echo "Searching..."
out="$(curl -sf -X POST "${BASE_URL}/search" \
  -H 'Content-Type: application/json' \
  -d '{"query":"S3 vector storage","top_k":3}')"

echo "$out" | grep -q '"results"' || {
  echo "Error: unexpected search response: ${out}" >&2
  exit 1
}

echo "OK: smoke-search"
echo "$out" | head -c 500
echo
