#!/usr/bin/env bash
# Stop and remove the pgvector compose service (ephemeral lab data).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"

echo "Stopping pgvector..."
docker compose -f "${REPO_ROOT}/docker-compose.yml" stop pgvector
docker compose -f "${REPO_ROOT}/docker-compose.yml" rm -f pgvector
echo "OK: pgvector stopped and removed"
