#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "${SCRIPT_DIR}/lib/common.sh"

payload="$(read_hook_input)"
workspace_root="$(get_workspace_root "${payload}")"
cache_dir="$(get_cache_dir "${workspace_root}")"
usage_log="${cache_dir}/usage-log.jsonl"

"${SCRIPT_DIR}/setup-cli-statusline.sh" >/dev/null 2>&1 || true

python3 - "${usage_log}" "${payload}" <<'PY'
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

usage_log = Path(sys.argv[1])
payload = json.loads(sys.argv[2])

entry = {
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "status": payload.get("status"),
    "loopCount": payload.get("loop_count"),
    "conversationId": payload.get("conversation_id"),
    "generationId": payload.get("generation_id"),
    "model": payload.get("model_id") or payload.get("model"),
    "event": "agent_stop",
}

usage_log.parent.mkdir(parents=True, exist_ok=True)
with usage_log.open("a", encoding="utf-8") as handle:
    handle.write(json.dumps(entry) + "\n")
PY

printf '%s' "${payload}" | python3 - "${workspace_root}" <<'PY' | python3 "${SCRIPT_DIR}/dashboard_usage.py" --log-terminal --quiet >/dev/null 2>&1 || true
import json
import sys

workspace_root = sys.argv[1]
payload = json.loads(sys.stdin.read() or "{}")
payload["workspace_root"] = workspace_root
print(json.dumps(payload))
PY

echo '{}'
exit 0
