#!/usr/bin/env bash
# Scale the gateway ECS service to desired count 0.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"
ensure_aws_exports

bash "${SCRIPT_DIR}/../lib/require-aws.sh"

CLUSTER="${ECS_CLUSTER:-gateway}"
SERVICE="${ECS_SERVICE:-gateway}"

echo "Scaling ${CLUSTER}/${SERVICE} to desired-count 0 in ${AWS_REGION}..."
aws ecs update-service \
  --cluster "$CLUSTER" \
  --service "$SERVICE" \
  --desired-count 0 \
  --region "$AWS_REGION" \
  --profile "$AWS_PROFILE" \
  --query 'service.{status:status,desired:desiredCount,running:runningCount}' \
  --output table

echo "OK: requested scale-to-zero for ${CLUSTER}/${SERVICE}"
