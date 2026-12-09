#!/usr/bin/env bash
# Week 6 local ingest: artifacts/parsed.jsonl → search API /ingest on 8001.
# AWS Lambda / S3 provision is deferred until the search API has a non-local URL.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"

BASE_URL="${BASE_URL:-http://127.0.0.1:8001}"
JSONL="${JSONL:-${REPO_ROOT}/artifacts/parsed.jsonl}"
ENDPOINT="${ENDPOINT:-${BASE_URL}/ingest}"

if [[ ! -f "$JSONL" ]]; then
  echo "Error: missing ${JSONL}. Run the week 6 parser first (src/parsing/parse.py)." >&2
  exit 1
fi

if ! curl -sf "${BASE_URL}/health" >/dev/null 2>&1; then
  echo "Error: search API not healthy at ${BASE_URL}." >&2
  echo "Start it with: bash scripts/week05/run-search-api.sh" >&2
  exit 1
fi

echo "Ingesting ${JSONL} → ${ENDPOINT}"
ENDPOINT="$ENDPOINT" JSONL="$JSONL" py - <<'PY'
import os
from pathlib import Path
from pipeline.batch_ingest import batch_ingest

batch_ingest(Path(os.environ["JSONL"]), os.environ["ENDPOINT"])
PY

echo "OK: local pipeline ingest finished"
echo "Note: AWS S3→Lambda runners are deferred (see scripts/README.md)."
