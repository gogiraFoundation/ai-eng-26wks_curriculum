#!/usr/bin/env bash
# Day 31–32 local ANN / hybrid benchmarks (need pgvector up).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"

bash "${SCRIPT_DIR}/up-pgvector.sh"
export DATABASE_URL="${DATABASE_URL:-postgresql://postgres:postgres@localhost:5433/postgres}"

echo "=== ann_benchmark ==="
py "${REPO_ROOT}/src/vectors_search/ann_benchmark.py"

echo "=== hybrid_filtered_search ==="
py "${REPO_ROOT}/src/vectors_search/hybrid_filtered_search.py"

echo "OK: week05 benchmarks finished"
