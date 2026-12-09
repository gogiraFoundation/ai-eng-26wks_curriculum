#!/usr/bin/env bash
# Build and run the gateway image with a writable ~/.aws mount for aws login cache.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"
ensure_aws_exports

bash "${SCRIPT_DIR}/../lib/require-aws.sh" --bedrock

IMAGE_TAG="${IMAGE_TAG:-gateway:local}"
PORT="${PORT:-8000}"

echo "Building ${IMAGE_TAG}..."
docker build -f "${REPO_ROOT}/docker/dockerfile" -t "$IMAGE_TAG" "$REPO_ROOT"

echo "Starting Redis (host)..."
docker compose -f "${REPO_ROOT}/docker-compose.yml" up -d redis

echo "Running ${IMAGE_TAG} on port ${PORT} (writable ~/.aws mount)..."
exec docker run --rm -p "${PORT}:8000" \
  -e LLM_PROVIDER=bedrock \
  -e AWS_REGION="$AWS_REGION" \
  -e AWS_PROFILE="$AWS_PROFILE" \
  -e BEDROCK_MODEL="${BEDROCK_MODEL:-eu.amazon.nova-micro-v1:0}" \
  -e REDIS_URL="${REDIS_URL:-redis://host.docker.internal:6379/0}" \
  -v "${HOME}/.aws:/home/appuser/.aws" \
  "$IMAGE_TAG"
