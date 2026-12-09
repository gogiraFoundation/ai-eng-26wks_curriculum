#!/usr/bin/env bash
# Start local Postgres + pgvector on host port 5433.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"

ready() {
  docker compose -f "${REPO_ROOT}/docker-compose.yml" exec -T pgvector pg_isready -U postgres >/dev/null 2>&1 \
    || docker exec pgvector-bench pg_isready -U postgres >/dev/null 2>&1 \
    || pg_isready -h 127.0.0.1 -p 5433 -U postgres >/dev/null 2>&1
}

if ready; then
  echo "OK: pgvector already accepting connections on 5433"
  echo "OK: DATABASE_URL=postgresql://postgres:postgres@localhost:5433/postgres"
  exit 0
fi

echo "Starting pgvector (compose service pgvector)..."
if ! docker compose -f "${REPO_ROOT}/docker-compose.yml" up -d pgvector; then
  if ready; then
    echo "OK: port 5433 already served by an existing Postgres/pgvector"
  else
    echo "Error: could not start pgvector and nothing is listening on 5433." >&2
    exit 1
  fi
fi

echo "Waiting for Postgres on 5433..."
deadline=$((SECONDS + 60))
until ready; do
  if (( SECONDS >= deadline )); then
    echo "Error: pgvector did not become ready in time." >&2
    exit 1
  fi
  sleep 1
done

echo "OK: DATABASE_URL=postgresql://postgres:postgres@localhost:5433/postgres"
