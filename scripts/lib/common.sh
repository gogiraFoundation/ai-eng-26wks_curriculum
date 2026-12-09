#!/usr/bin/env bash
# Repo root, Python, PYTHONPATH, and AWS profile/region defaults.
# Source from a bash script (not zsh). Prefer absolute path to this file.

_scripts_lib_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# Guard: this file must live in scripts/lib/
if [[ ! -f "${_scripts_lib_dir}/env.sh" ]]; then
  echo "Error: scripts/lib/env.sh not found next to common.sh (${_scripts_lib_dir})." >&2
  exit 1
fi

REPO_ROOT="${REPO_ROOT:-$(cd "${_scripts_lib_dir}/../.." && pwd)}"
ENV_FILE="${ENV_FILE:-$REPO_ROOT/.env}"

# shellcheck source=env.sh
source "${_scripts_lib_dir}/env.sh"

cd "$REPO_ROOT"

profile="$(env_optional AWS_PROFILE || true)"
region="$(env_optional REGION || true)"
[[ -z "$profile" ]] && profile="${AWS_PROFILE:-agent-toolkit}"
[[ -z "$region" ]] && region="${AWS_REGION:-eu-north-1}"

export AWS_PROFILE="$profile"
export AWS_REGION="$region"
export AWS_DEFAULT_REGION="$region"
export PYTHONPATH="${PYTHONPATH:-src}"

PYTHON="${PYTHON:-$REPO_ROOT/.venv/bin/python}"
UVICORN="${UVICORN:-$REPO_ROOT/.venv/bin/uvicorn}"

if [[ ! -x "$PYTHON" ]]; then
  echo "Error: missing venv python at ${PYTHON}. Create .venv and install requirements." >&2
  exit 1
fi

py() {
  "$PYTHON" "$@"
}

ensure_aws_exports() {
  export AWS_PROFILE AWS_REGION AWS_DEFAULT_REGION PYTHONPATH
}
