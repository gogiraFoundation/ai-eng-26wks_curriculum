#!/usr/bin/env bash
# Week 2 FastAPI extract service on port 8000 (stub generator).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"

PORT="${PORT:-8000}"
echo "Extract API: http://127.0.0.1:${PORT}/extract"
echo "Smoke:       bash scripts/week02/smoke-extract.sh"
exec "$UVICORN" app.app:app --reload --host 127.0.0.1 --port "$PORT"
