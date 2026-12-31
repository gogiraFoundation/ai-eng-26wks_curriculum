#!/usr/bin/env bash
# Week 3 Day 20 prompt harness → reports/prompt-cost-latency.md
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"
ensure_aws_exports

bash "${SCRIPT_DIR}/../lib/require-aws.sh" --bedrock
py "${REPO_ROOT}/scripts/prompt_harness.py"
