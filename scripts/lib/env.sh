#!/usr/bin/env bash
# Shared .env line parser. Does not source the file.
# Expects ENV_FILE and (optionally) REPO_ROOT to be set by the caller.

env_get() {
  local key="$1" line value
  if [[ ! -f "${ENV_FILE}" ]]; then
    echo "Error: missing ${ENV_FILE}." >&2
    exit 1
  fi
  line="$(grep -E "^${key}=" "$ENV_FILE" | tail -n 1 || true)"
  if [[ -z "$line" ]]; then
    echo "Error: ${key} is missing from ${ENV_FILE}." >&2
    exit 1
  fi
  value="${line#*=}"
  value="${value%\"}"
  value="${value#\"}"
  printf '%s' "$value"
}

env_optional() {
  local key="$1" line value
  [[ -f "${ENV_FILE}" ]] || return 0
  line="$(grep -E "^${key}=" "$ENV_FILE" | tail -n 1 || true)"
  [[ -z "$line" ]] && return 0
  value="${line#*=}"
  value="${value%\"}"
  value="${value#\"}"
  printf '%s' "$value"
}
