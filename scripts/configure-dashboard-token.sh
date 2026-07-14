#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "Connecting dashboard usage (context-cache plugin)..."
echo ""

if python3 "${SCRIPT_DIR}/dashboard_usage.py" --auto-connect; then
  echo ""
  echo "Done. CLI status line will show your dashboard usage automatically."
  exit 0
fi

echo ""
echo "Automatic connect failed. Falling back to manual browser token setup."
echo ""
exec "${SCRIPT_DIR}/configure-dashboard-token.sh" "$@"
