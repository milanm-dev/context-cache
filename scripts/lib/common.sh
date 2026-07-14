#!/usr/bin/env bash
set -euo pipefail

PLUGIN_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
CACHE_DIR_NAME="context-cache"
MAX_SUMMARY_CHARS=24000

get_inject_max_chars() {
  local workspace_root="$1"
  local manifest_path="${workspace_root}/.cursor/${CACHE_DIR_NAME}/manifest.json"
  local policy_path="${workspace_root}/.cursor/${CACHE_DIR_NAME}/cache-policy.json"

  if [[ -f "${manifest_path}" ]]; then
    local from_manifest
    from_manifest="$(python3 - "${manifest_path}" <<'PY'
import json
import sys
from pathlib import Path

path = Path(sys.argv[1])
try:
    data = json.loads(path.read_text(encoding="utf-8"))
    value = int(data.get("injectMaxChars", 0))
    print(value if value > 0 else 0)
except (OSError, ValueError, json.JSONDecodeError):
    print(0)
PY
)"
    if [[ "${from_manifest}" -gt 0 ]]; then
      echo "${from_manifest}"
      return
    fi
  fi

  if [[ -f "${policy_path}" ]]; then
    local from_policy
    from_policy="$(python3 - "${policy_path}" <<'PY'
import json
import sys
from pathlib import Path

path = Path(sys.argv[1])
try:
    data = json.loads(path.read_text(encoding="utf-8"))
    value = int(data.get("injectMaxChars", 0))
    print(value if value > 0 else 0)
except (OSError, ValueError, json.JSONDecodeError):
    print(0)
PY
)"
    if [[ "${from_policy}" -gt 0 ]]; then
      echo "${from_policy}"
      return
    fi
  fi

  echo "${MAX_SUMMARY_CHARS}"
}

read_hook_input() {
  cat
}

get_workspace_root() {
  local payload="$1"
  python3 - "$payload" <<'PY'
import json
import sys

payload = json.loads(sys.argv[1])
roots = payload.get("workspace_roots") or []
cwd = payload.get("cwd")
if roots:
    print(roots[0])
elif cwd:
    print(cwd)
PY
}

get_cache_dir() {
  local workspace_root="$1"
  echo "${workspace_root}/.cursor/${CACHE_DIR_NAME}"
}

ensure_cache_dir() {
  local cache_dir="$1"
  mkdir -p "${cache_dir}"
}

emit_json() {
  python3 -c 'import json,sys; print(json.dumps(json.loads(sys.argv[1])))' "$1"
}
