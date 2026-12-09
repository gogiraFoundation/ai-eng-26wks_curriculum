#!/usr/bin/env bash
# Day 35: small S3 Vectors trial in eu-north-1, then tear down the same day.
# Requires s3vectors:* on the caller (may need a policy attach beyond week-1 IAM).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../lib/common.sh
source "${SCRIPT_DIR}/../lib/common.sh"
ensure_aws_exports

bash "${SCRIPT_DIR}/../lib/require-aws.sh"

STATE_FILE="${REPO_ROOT}/artifacts/s3-vectors-trial.env"
WORKDIR="$(mktemp -d "${TMPDIR:-/tmp}/s3v-XXXXXX")"
trap 'rm -rf "$WORKDIR"' EXIT
mkdir -p "${REPO_ROOT}/artifacts"

ACCOUNT_ID="$(aws sts get-caller-identity --profile "$AWS_PROFILE" --region "$AWS_REGION" --query Account --output text)"
SUFFIX="$(date +%Y%m%d%H%M%S)"
VECTOR_BUCKET="${VECTOR_BUCKET:-lab-s3v-${ACCOUNT_ID}-${SUFFIX}}"
INDEX_NAME="${INDEX_NAME:-lab-index-384}"
DIMENSION="${DIMENSION:-384}"
COUNT="${COUNT:-100}"

VECTOR_BUCKET="$(echo "$VECTOR_BUCKET" | tr '[:upper:]' '[:lower:]' | cut -c1-63)"

if ! aws s3vectors help >/dev/null 2>&1; then
  echo "Error: AWS CLI has no s3vectors commands. Upgrade AWS CLI v2." >&2
  exit 1
fi

echo "Creating vector bucket ${VECTOR_BUCKET} in ${AWS_REGION}..."
aws s3vectors create-vector-bucket \
  --vector-bucket-name "$VECTOR_BUCKET" \
  --region "$AWS_REGION" \
  --profile "$AWS_PROFILE"

echo "Creating index ${INDEX_NAME} (dim=${DIMENSION}, cosine)..."
aws s3vectors create-index \
  --vector-bucket-name "$VECTOR_BUCKET" \
  --index-name "$INDEX_NAME" \
  --data-type float32 \
  --dimension "$DIMENSION" \
  --distance-metric cosine \
  --region "$AWS_REGION" \
  --profile "$AWS_PROFILE"

echo "Generating and upserting ${COUNT} synthetic vectors..."
VECTORS_FILE="${WORKDIR}/vectors.json"
QUERY_FILE="${WORKDIR}/query.json"

DIMENSION="$DIMENSION" COUNT="$COUNT" VECTORS_FILE="$VECTORS_FILE" QUERY_FILE="$QUERY_FILE" py - <<'PY'
import json, math, os, random

dim = int(os.environ["DIMENSION"])
n = int(os.environ["COUNT"])
random.seed(42)

def unit(seed: int):
    random.seed(seed)
    v = [random.uniform(-1.0, 1.0) for _ in range(dim)]
    norm = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / norm for x in v]

vectors = [
    {"key": f"doc-{i:03d}", "data": {"float32": unit(i)}, "metadata": {"i": i}}
    for i in range(n)
]
with open(os.environ["VECTORS_FILE"], "w", encoding="utf-8") as f:
    json.dump(vectors, f)
with open(os.environ["QUERY_FILE"], "w", encoding="utf-8") as f:
    json.dump({"float32": unit(0)}, f)
print(f"wrote {n} vectors")
PY

VECTOR_BUCKET="$VECTOR_BUCKET" INDEX_NAME="$INDEX_NAME" \
AWS_REGION="$AWS_REGION" AWS_PROFILE="$AWS_PROFILE" VECTORS_FILE="$VECTORS_FILE" \
py - <<'PY'
import json, os, subprocess

with open(os.environ["VECTORS_FILE"], encoding="utf-8") as f:
    vectors = json.load(f)
bucket = os.environ["VECTOR_BUCKET"]
index = os.environ["INDEX_NAME"]
region = os.environ["AWS_REGION"]
profile = os.environ["AWS_PROFILE"]
batch = 100
for start in range(0, len(vectors), batch):
    chunk = vectors[start:start + batch]
    path = os.environ["VECTORS_FILE"] + f".batch{start}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(chunk, f)
    subprocess.check_call([
        "aws", "s3vectors", "put-vectors",
        "--vector-bucket-name", bucket,
        "--index-name", index,
        "--vectors", f"file://{path}",
        "--region", region,
        "--profile", profile,
    ])
print(f"put {len(vectors)} vectors")
PY

echo "Querying nearest neighbours..."
aws s3vectors query-vectors \
  --vector-bucket-name "$VECTOR_BUCKET" \
  --index-name "$INDEX_NAME" \
  --query-vector "file://${QUERY_FILE}" \
  --top-k 5 \
  --region "$AWS_REGION" \
  --profile "$AWS_PROFILE" \
  --output json | head -c 800
echo

cat >"$STATE_FILE" <<EOF
VECTOR_BUCKET=${VECTOR_BUCKET}
INDEX_NAME=${INDEX_NAME}
AWS_REGION=${AWS_REGION}
EOF

echo
echo "Wrote ${STATE_FILE}"
echo "IMPORTANT: tear down the same day:"
echo "  bash scripts/week05/teardown-s3-vectors.sh"
