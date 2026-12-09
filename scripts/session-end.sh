#!/usr/bin/env bash
# List hourly resources; print teardown hints. Does not delete by default.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "${SCRIPT_DIR}/lib/common.sh"
ensure_aws_exports

echo "session-end: listing hourly resources in ${AWS_REGION} (profile=${AWS_PROFILE})"
set +e
bash "${REPO_ROOT}/infra/session-resources.sh"
status=$?
set -e

echo
echo "Teardown hints (root required for delete/stop):"
echo "  bash infra/session-resources.sh teardown"
echo "  bash infra/session-resources.sh \"teardown data\"   # also OpenSearch domains"
echo "  bash infra/iam-setup/scripts/iam-destroy-resource.sh teardown"
echo "Week 5 S3 Vectors trial:"
echo "  bash scripts/week05/teardown-s3-vectors.sh"

if [[ "$status" -eq 2 ]]; then
  echo "WARNING: session-resources reported active billable resources (exit 2)." >&2
fi
exit 0
