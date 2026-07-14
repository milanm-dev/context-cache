#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "${SCRIPT_DIR}/lib/common.sh"

payload="$(read_hook_input)"
workspace_root="$(get_workspace_root "${payload}")"
cache_dir="$(get_cache_dir "${workspace_root}")"
manifest_path="${cache_dir}/manifest.json"
max_age_seconds=3600

should_rebuild() {
  if [[ ! -f "${manifest_path}" ]]; then
    return 0
  fi

  python3 - "${manifest_path}" "${max_age_seconds}" <<'PY'
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

manifest_path = Path(sys.argv[1])
max_age_seconds = int(sys.argv[2])

data = json.loads(manifest_path.read_text(encoding="utf-8"))
generated_at = datetime.fromisoformat(data["generatedAt"].replace("Z", "+00:00"))
age = (datetime.now(timezone.utc) - generated_at).total_seconds()
print("1" if age >= max_age_seconds else "0")
PY
}

if [[ "$(should_rebuild)" == "1" ]]; then
  python3 "${SCRIPT_DIR}/build_context_cache.py" "${workspace_root}" >/dev/null 2>&1 || true
fi

"${SCRIPT_DIR}/setup-cli-statusline.sh" >/dev/null 2>&1 || true
python3 "${SCRIPT_DIR}/ensure_zero_config.py" "${workspace_root}" --json >/dev/null 2>&1 || true

LOG_FILE="${HOME}/.cursor/context-cache/terminal-usage.log"
mkdir -p "$(dirname "${LOG_FILE}")"
if [[ ! -s "${LOG_FILE}" ]]; then
  {
    echo "=== context-cache Agent usage monitor ==="
    echo "This log updates automatically after each Agent prompt."
    echo "---"
  } > "${LOG_FILE}"
fi

exit 0
