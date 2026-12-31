#!/usr/bin/env bash
# Recall@5 / MRR eval against search API on 8001.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"

ENDPOINT="${ENDPOINT:-http://127.0.0.1:8001/search}"

if ! curl -sf "${ENDPOINT%/search}/health" >/dev/null 2>&1; then
  echo "Error: search API not healthy (expected ${ENDPOINT%/search})." >&2
  echo "Start it with: bash scripts/week05/run-search-api.sh" >&2
  exit 1
fi

py "${REPO_ROOT}/src/vectors_search/eval_recall.py" --endpoint "$ENDPOINT"
