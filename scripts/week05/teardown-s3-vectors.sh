#!/usr/bin/env bash
# Delete the S3 Vectors index and bucket recorded by s3-vectors-trial.sh.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"
ensure_aws_exports

bash "${SCRIPT_DIR}/../lib/require-aws.sh"

STATE_FILE="${REPO_ROOT}/artifacts/s3-vectors-trial.env"
if [[ ! -f "$STATE_FILE" ]]; then
  echo "Error: missing ${STATE_FILE}. Nothing to tear down (or set VECTOR_BUCKET/INDEX_NAME)." >&2
  exit 1
fi

# shellcheck disable=SC1090
source "$STATE_FILE"
: "${VECTOR_BUCKET:?}"
: "${INDEX_NAME:?}"
REGION_USE="${AWS_REGION:-eu-north-1}"

echo "Deleting index ${INDEX_NAME} in bucket ${VECTOR_BUCKET}..."
aws s3vectors delete-index \
  --vector-bucket-name "$VECTOR_BUCKET" \
  --index-name "$INDEX_NAME" \
  --region "$REGION_USE" \
  --profile "$AWS_PROFILE" || true

echo "Deleting vector bucket ${VECTOR_BUCKET}..."
aws s3vectors delete-vector-bucket \
  --vector-bucket-name "$VECTOR_BUCKET" \
  --region "$REGION_USE" \
  --profile "$AWS_PROFILE"

rm -f "$STATE_FILE"
echo "OK: S3 Vectors trial torn down; removed ${STATE_FILE}"
