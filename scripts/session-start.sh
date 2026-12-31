#!/usr/bin/env bash
# Sign in with short-lived profile credentials and verify Bedrock access.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "${SCRIPT_DIR}/lib/common.sh"
ensure_aws_exports

unset AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN AWS_BEARER_TOKEN_BEDROCK || true

echo "session-start: profile=${AWS_PROFILE} region=${AWS_REGION}"
bash "${REPO_ROOT}/infra/iam-setup/scripts/auth.sh" sign-in
bash "${SCRIPT_DIR}/lib/require-aws.sh" --bedrock

echo
echo "Session ready. Child scripts inherit AWS_PROFILE=${AWS_PROFILE}."
echo "End of session: bash scripts/session-end.sh"
