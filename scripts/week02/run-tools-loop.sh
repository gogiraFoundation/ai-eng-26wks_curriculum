#!/usr/bin/env bash
# Week 2 Day 10: Bedrock tool-use loop until end_turn.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"
ensure_aws_exports

bash "${SCRIPT_DIR}/../lib/require-aws.sh" --bedrock
unset AWS_BEARER_TOKEN_BEDROCK || true

py "${REPO_ROOT}/src/tools_loop.py"
