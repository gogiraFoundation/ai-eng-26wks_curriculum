#!/usr/bin/env bash
# Week 3 prompt cache + variants benchmarks (writes under reports/).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"
ensure_aws_exports

bash "${SCRIPT_DIR}/../lib/require-aws.sh" --bedrock

echo "=== benchmark_prompt_cache ==="
py "${REPO_ROOT}/scripts/benchmark_prompt_cache.py"

echo "=== benchmark_prompt_variants ==="
py "${REPO_ROOT}/scripts/benchmark_prompt_variants.py"

echo "OK: week03 benchmarks finished"
