#!/usr/bin/env bash
# Local gateway + Redis against Bedrock (port 8000).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"
ensure_aws_exports

bash "${SCRIPT_DIR}/../lib/require-aws.sh" --bedrock

echo "Starting Redis..."
docker compose -f "${REPO_ROOT}/docker-compose.yml" up -d redis

export LLM_PROVIDER="${LLM_PROVIDER:-bedrock}"
export BEDROCK_MODEL="${BEDROCK_MODEL:-eu.amazon.nova-micro-v1:0}"
export REDIS_URL="${REDIS_URL:-redis://127.0.0.1:6379/0}"

echo "Gateway: http://127.0.0.1:8000  (LLM_PROVIDER=${LLM_PROVIDER} model=${BEDROCK_MODEL})"
echo "Smoke:   bash scripts/week04/smoke-bedrock-sse.sh"
exec "$UVICORN" gateway.main:app --reload --host 127.0.0.1 --port 8000
