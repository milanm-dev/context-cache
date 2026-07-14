#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "${SCRIPT_DIR}/lib/common.sh"

payload="$(read_hook_input)"
workspace_root="$(get_workspace_root "${payload}")"
cache_dir="$(get_cache_dir "${workspace_root}")"
summary_path="${cache_dir}/summary.md"
manifest_path="${cache_dir}/manifest.json"

python3 "${SCRIPT_DIR}/ensure_zero_config.py" "${workspace_root}" --minimal >/dev/null 2>&1 || true

if [[ ! -f "${manifest_path}" ]]; then
  python3 "${SCRIPT_DIR}/build_context_cache.py" "${workspace_root}" >/dev/null
fi

inject_max_chars="$(get_inject_max_chars "${workspace_root}")"

if [[ ! -f "${summary_path}" ]]; then
  echo '{}'
  exit 0
fi

payload_json="$(python3 -c 'import json,sys; print(json.dumps(json.load(sys.stdin)))' <<<"${payload}")"

python3 "${SCRIPT_DIR}/inject_session_context.py" \
  "${summary_path}" \
  "${inject_max_chars}" \
  "${cache_dir}/architecture.md" \
  "${workspace_root}" \
  "${payload_json}"
