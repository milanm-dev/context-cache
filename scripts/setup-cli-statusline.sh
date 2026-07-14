#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STATUSLINE_SCRIPT="${SCRIPT_DIR}/token-statusline.sh"
CLI_CONFIG="${HOME}/.cursor/cli-config.json"

python3 - "${CLI_CONFIG}" "${STATUSLINE_SCRIPT}" <<'PY'
import json
import os
import sys
from pathlib import Path

config_path = Path(sys.argv[1])
statusline_script = sys.argv[2]

config: dict = {}
if config_path.is_file():
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        config = {}

config["statusLine"] = {
    "type": "command",
    "command": statusline_script,
    "padding": 2,
    "updateIntervalMs": 500,
    "timeoutMs": 2000,
}

config_path.parent.mkdir(parents=True, exist_ok=True)
config_path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
print(json.dumps({"status": "ok", "configPath": str(config_path)}))
PY
