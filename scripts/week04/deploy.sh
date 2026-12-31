#!/usr/bin/env bash
# Root-only: GitHub OIDC + ECS bootstrap for the gateway.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"
ensure_aws_exports

export ALLOW_ROOT=1
bash "${SCRIPT_DIR}/../lib/require-aws.sh"

arn="$(aws sts get-caller-identity --profile "$AWS_PROFILE" --region "$AWS_REGION" --query Arn --output text)"
if [[ "$arn" != *:root ]]; then
  echo "Error: deploy.sh requires account root (got ${arn})." >&2
  echo "bash infra/iam-setup/scripts/auth.sh sign-in  # choose root, then re-run" >&2
  exit 1
fi

AWS_ACCOUNT_ID="$(env_optional AWS_ACCOUNT_ID || true)"
GITHUB_ORG="${GITHUB_ORG:-$(env_optional GITHUB_ORG || true)}"
GITHUB_REPO="${GITHUB_REPO:-$(env_optional GITHUB_REPO || true)}"

: "${AWS_ACCOUNT_ID:?Set AWS_ACCOUNT_ID in .env}"
: "${GITHUB_ORG:?Set GITHUB_ORG in the environment}"
: "${GITHUB_REPO:?Set GITHUB_REPO in the environment}"

export AWS_ACCOUNT_ID AWS_REGION AWS_PROFILE GITHUB_ORG GITHUB_REPO

echo "deploy: bootstrap-iam (OIDC + roles)..."
bash "${REPO_ROOT}/infra/gateway/bootstrap-iam.sh"

echo "deploy: bootstrap-ecs (ECR + Fargate)..."
bash "${REPO_ROOT}/infra/gateway/bootstrap-ecs.sh"

echo
echo "Set these GitHub Actions repository variables/secrets:"
echo "  AWS_REGION=${AWS_REGION}"
echo "  ECR_REPOSITORY=gateway"
echo "  ECS_CLUSTER=gateway"
echo "  ECS_SERVICE=gateway"
echo "  AWS_DEPLOY_ROLE_ARN=arn:aws:iam::${AWS_ACCOUNT_ID}:role/github-deploy-gateway"
echo
echo "Sign the profile back in as the daily IAM user:"
echo "  bash infra/iam-setup/scripts/auth.sh sign-in"
echo "Scale to zero when idle:"
echo "  bash scripts/week04/scale-to-zero.sh"
