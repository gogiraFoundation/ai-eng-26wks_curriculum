#!/usr/bin/env bash
# Happy-path + 422 checks from src/app/app.md.
set -euo pipefail

BASE_URL="${BASE_URL:-http://127.0.0.1:8000}"
TIMEOUT_SECS="${TIMEOUT_SECS:-30}"

echo "Waiting for ${BASE_URL}/docs ..."
deadline=$((SECONDS + TIMEOUT_SECS))
until curl -sf "${BASE_URL}/docs" >/dev/null 2>&1 || curl -sf "${BASE_URL}/openapi.json" >/dev/null 2>&1; do
  if (( SECONDS >= deadline )); then
    echo "Error: extract API not up at ${BASE_URL}." >&2
    echo "Start it with: bash scripts/week02/run-extract-api.sh" >&2
    exit 1
  fi
  sleep 1
done

echo "POST /extract (happy path)..."
code="$(curl -sS -o /tmp/extract-ok.json -w '%{http_code}' -X POST "${BASE_URL}/extract" \
  -H 'Content-Type: application/json' \
  -d '{"text":"Invoice INV-1 from Acme for 100.00 USD"}')"
if [[ "$code" != "200" ]]; then
  echo "Error: expected HTTP 200, got ${code}" >&2
  cat /tmp/extract-ok.json >&2
  exit 1
fi

echo "POST /extract (missing body → 422)..."
code="$(curl -sS -o /tmp/extract-422.json -w '%{http_code}' -X POST "${BASE_URL}/extract" \
  -H 'Content-Type: application/json' \
  -d '{}')"
if [[ "$code" != "422" ]]; then
  echo "Error: expected HTTP 422, got ${code}" >&2
  cat /tmp/extract-422.json >&2
  exit 1
fi

echo "OK: smoke-extract (200 + 422)"
