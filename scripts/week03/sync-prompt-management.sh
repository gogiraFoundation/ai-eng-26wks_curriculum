#!/usr/bin/env bash
# Create/update Bedrock Prompt Management extract prompts (v1 then v2).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"
ensure_aws_exports

bash "${SCRIPT_DIR}/../lib/require-aws.sh" --bedrock

echo "=== create_prompt_management_v1 ==="
py "${REPO_ROOT}/scripts/create_prompt_management_v1.py" || {
  echo "WARNING: v1 create failed (prompt may already exist). Continuing." >&2
}

echo "=== create_prompt_management_v2 ==="
py "${REPO_ROOT}/scripts/create_prompt_management_v2.py" || {
  echo "WARNING: v2 create failed (prompt may already exist)." >&2
}

echo "OK: sync-prompt-management finished"
