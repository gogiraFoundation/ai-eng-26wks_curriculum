#!/usr/bin/env bash
# Local semantic search API on port 8001 (pgvector on 5433).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"

bash "${SCRIPT_DIR}/up-pgvector.sh"

export DATABASE_URL="${DATABASE_URL:-postgresql://postgres:postgres@localhost:5433/postgres}"
PORT="${PORT:-8001}"

echo "Search API: http://127.0.0.1:${PORT}"
echo "Smoke:      bash scripts/week05/smoke-search.sh"
exec "$UVICORN" src.vectors_search.search_api:app --host 127.0.0.1 --port "$PORT"
