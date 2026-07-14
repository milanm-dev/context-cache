#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PRICING_FILE="${SCRIPT_DIR}/lib/model-pricing.json"
DASHBOARD_SCRIPT="${SCRIPT_DIR}/dashboard_usage.py"

payload="$(cat)"

python3 - "${PRICING_FILE}" "${DASHBOARD_SCRIPT}" "${payload}" <<'PY'
import json
import subprocess
import sys
from pathlib import Path

pricing_path = Path(sys.argv[1])
dashboard_script = Path(sys.argv[2])
payload = json.loads(sys.argv[3] or "{}")

def fmt_tokens(value: int) -> str:
    if value >= 1_000_000:
        return f"{value / 1_000_000:.2f}M"
    if value >= 1_000:
        return f"{value / 1_000:.1f}K"
    return str(value)

context = payload.get("context_window") or {}
used_pct = context.get("used_percentage")
ctx_label = "ctx ?"
if used_pct is not None:
    try:
        ctx_label = f"ctx {float(used_pct):.0f}%"
    except (TypeError, ValueError):
        ctx_label = "ctx ?"

dashboard_line = None
try:
    result = subprocess.run(
        [sys.executable, str(dashboard_script), "--json"],
        capture_output=True,
        text=True,
        timeout=3,
        check=False,
    )
    if result.returncode == 0 and result.stdout.strip():
        dashboard = json.loads(result.stdout)
        if dashboard.get("error") == "missing_session_token":
            dashboard_line = "\033[33m/connect-dashboard-usage\033[0m"
        elif dashboard.get("error"):
            dashboard_line = "\033[31mdashboard unavailable\033[0m"
        else:
            last_event = dashboard.get("lastEvent") or {}
            today = dashboard.get("today") or {}
            model = last_event.get("model") or "latest"
            last_cost = last_event.get("costUsd")
            today_cost = today.get("costUsd")
            parts = [
                f"\033[36m{model}\033[0m",
                f"in {fmt_tokens(int(last_event.get('inputTokens') or 0))}",
                f"out {fmt_tokens(int(last_event.get('outputTokens') or 0))}",
            ]
            if last_cost is not None:
                parts.append(f"\033[33m${float(last_cost):.4f}\033[0m")
            if today_cost is not None:
                parts.append(f"today \033[33m${float(today_cost):.2f}\033[0m")

            savings_script = dashboard_script.parent / "record_cache_savings.py"
            if savings_script.is_file():
                try:
                    savings_result = subprocess.run(
                        [sys.executable, str(savings_script), "summary", "--fragment"],
                        capture_output=True,
                        text=True,
                        timeout=2,
                        check=False,
                    )
                    savings_line = savings_result.stdout.strip()
                    if savings_line:
                        parts.append(f"\033[32m{savings_line}\033[0m")
                except Exception:
                    pass

            parts.append(ctx_label)
            dashboard_line = "  ".join(parts)
except Exception:
    dashboard_line = None

if dashboard_line:
    print(dashboard_line)
    raise SystemExit(0)

pricing = json.loads(pricing_path.read_text(encoding="utf-8"))
model = payload.get("model") or {}
model_id = (model.get("id") or payload.get("model_id") or payload.get("model") or "default").lower()
display_name = model.get("display_name") or model_id

def pick_pricing(model_key: str) -> dict:
    models = pricing.get("models") or {}
    for key, rates in models.items():
        if key in model_key:
            return rates
    return pricing.get("default") or {
        "inputPerMillion": 3.0,
        "outputPerMillion": 15.0,
        "cacheReadPerMillion": 0.3,
        "cacheWritePerMillion": 3.75,
    }

rates = pick_pricing(model_id)
current_usage = context.get("current_usage") or {}

def as_int(value) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0

input_tokens = as_int(
    current_usage.get("input_tokens")
    or current_usage.get("inputTokens")
    or current_usage.get("prompt_tokens")
)
output_tokens = as_int(
    current_usage.get("output_tokens")
    or current_usage.get("outputTokens")
    or current_usage.get("completion_tokens")
)

def cost(tokens: int, per_million: float) -> float:
    return (tokens / 1_000_000.0) * per_million

estimated_cost = (
    cost(input_tokens, rates["inputPerMillion"])
    + cost(output_tokens, rates["outputPerMillion"])
)

if input_tokens or output_tokens:
    print(
        f"\033[90m{display_name}\033[0m  "
        f"in {fmt_tokens(input_tokens)}  "
        f"out {fmt_tokens(output_tokens)}  "
        f"est \033[33m${estimated_cost:.4f}\033[0m  "
        f"{ctx_label}"
    )
else:
    total_input = context.get("total_input_tokens")
    if total_input:
        print(
            f"\033[90m{display_name}\033[0m  "
            f"session ~{fmt_tokens(int(total_input))} in  "
            f"{ctx_label}"
        )
    else:
        print(f"\033[90m{display_name}\033[0m  {ctx_label}")
PY
