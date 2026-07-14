#!/usr/bin/env bash
set -euo pipefail

LOG_FILE="${HOME}/.cursor/context-cache/terminal-usage.log"
mkdir -p "$(dirname "${LOG_FILE}")"
touch "${LOG_FILE}"

if [[ ! -s "${LOG_FILE}" ]]; then
  {
    echo "=== context-cache Agent usage monitor ==="
    echo "New Agent prompts will append lines here automatically."
    echo "Dashboard source: cursor.com/dashboard/usage"
    echo "---"
  } >> "${LOG_FILE}"
fi

echo "Watching Agent usage in: ${LOG_FILE}"
echo "Leave this terminal open while using Agent chat."
echo "Press Ctrl+C to stop watching."
echo "---"
tail -f "${LOG_FILE}"
