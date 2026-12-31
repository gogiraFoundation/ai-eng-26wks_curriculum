#!/usr/bin/env bash
# Fail fast unless AWS_PROFILE has usable credentials.
# Daily labs refuse account root unless ALLOW_ROOT=1.
# Usage: bash scripts/lib/require-aws.sh [--bedrock]
set -euo pipefail

_scripts_lib_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=common.sh
source "${_scripts_lib_dir}/common.sh"
ensure_aws_exports

CHECK_BEDROCK=0
for arg in "$@"; do
  case "$arg" in
    --bedrock) CHECK_BEDROCK=1 ;;
    -h|--help)
      echo "Usage: $(basename "$0") [--bedrock]"
      exit 0
      ;;
    *)
      echo "Error: unknown argument: ${arg}" >&2
      exit 1
      ;;
  esac
done

arn=""
if ! arn="$(aws sts get-caller-identity --profile "$AWS_PROFILE" --region "$AWS_REGION" --query Arn --output text 2>/dev/null)"; then
  echo "Error: no credentials for profile=${AWS_PROFILE}." >&2
  echo "Run: bash scripts/session-start.sh" >&2
  exit 1
fi

if [[ "$arn" == *:root ]]; then
  if [[ "${ALLOW_ROOT:-0}" != "1" ]]; then
    echo "Error: daily lab runners refuse root (${arn})." >&2
    echo "Sign in as the IAM user: bash infra/iam-setup/scripts/auth.sh sign-in" >&2
    echo "Set ALLOW_ROOT=1 only for deploy/teardown helpers that need root." >&2
    exit 1
  fi
  echo "OK: root session allowed (ALLOW_ROOT=1) profile=${AWS_PROFILE}"
else
  echo "OK: caller ${arn} profile=${AWS_PROFILE} region=${AWS_REGION}"
fi

if [[ "$CHECK_BEDROCK" -eq 1 ]]; then
  if ! aws bedrock list-inference-profiles \
    --region "$AWS_REGION" \
    --profile "$AWS_PROFILE" \
    --type-equals SYSTEM_DEFINED \
    --max-results 1 \
    --query 'inferenceProfileSummaries[0].inferenceProfileId' \
    --output text >/dev/null; then
    echo "Error: Bedrock list-inference-profiles failed for profile=${AWS_PROFILE}." >&2
    exit 1
  fi
  echo "OK: Bedrock inference profiles reachable in ${AWS_REGION}"
fi
