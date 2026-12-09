#!/usr/bin/env bash
# SSE smoke against local gateway /chat/stream.
set -euo pipefail

BASE_URL="${BASE_URL:-http://127.0.0.1:8000}"
TIMEOUT_SECS="${TIMEOUT_SECS:-60}"

echo "Waiting for ${BASE_URL}/health ..."
deadline=$((SECONDS + TIMEOUT_SECS))
until curl -sf "${BASE_URL}/health" >/dev/null 2>&1; do
  if (( SECONDS >= deadline )); then
    echo "Error: gateway not healthy at ${BASE_URL} within ${TIMEOUT_SECS}s." >&2
    echo "Start it with: bash scripts/week04/run-local.sh" >&2
    exit 1
  fi
  sleep 1
done

tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT

echo "POST ${BASE_URL}/chat/stream (Bedrock)..."
curl -sS -N --max-time 90 -X POST "${BASE_URL}/chat/stream" \
  -H 'Content-Type: application/json' \
  -d '{"provider":"bedrock","messages":[{"role":"user","content":"Say hello in five words."}],"temperature":0}' \
  >"$tmp" || true

if grep -q '^event: error' "$tmp"; then
  echo "Error: SSE returned event: error" >&2
  cat "$tmp" >&2
  exit 1
fi

if ! grep -q '^event: usage' "$tmp"; then
  echo "Error: expected event: usage in SSE stream" >&2
  cat "$tmp" >&2
  exit 1
fi

echo "OK: smoke-bedrock-sse saw event: usage"
grep -E '^event: (token|usage)' "$tmp" | head -n 20
