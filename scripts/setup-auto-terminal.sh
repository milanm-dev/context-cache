#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORKSPACE_ROOT="${1:-.}"

shift $(( $# > 0 && "${1:-}" == "${WORKSPACE_ROOT}" ? 1 : 0 )) 2>/dev/null || true

if [[ "${1:-}" == "--uninstall" ]]; then
  python3 "${SCRIPT_DIR}/setup_auto_terminal.py" "${WORKSPACE_ROOT}" --uninstall "$@"
else
  python3 "${SCRIPT_DIR}/ensure_zero_config.py" "${WORKSPACE_ROOT}" "$@"
fi
