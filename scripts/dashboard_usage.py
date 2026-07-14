#!/usr/bin/env python3
"""Fetch usage data from the unofficial Cursor dashboard API."""

from __future__ import annotations

import argparse
import base64
import json
import os
import platform
import sqlite3
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

CONFIG_PATH = Path.home() / ".cursor" / "context-cache" / "config.json"
CACHE_PATH = Path.home() / ".cursor" / "context-cache" / "usage-cache.json"
TERMINAL_LOG_PATH = Path.home() / ".cursor" / "context-cache" / "terminal-usage.log"
DEFAULT_CACHE_TTL_SECONDS = 30


def load_config() -> dict[str, Any]:
    if not CONFIG_PATH.is_file():
        return {}
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def save_config(config: dict[str, Any]) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    CONFIG_PATH.chmod(0o600)


def normalize_token(token: str) -> str:
    value = token.strip().strip('"').strip("'")
    if "%3A%3A" not in value and "::" in value:
        value = value.replace("::", "%3A%3A")
    return value


def request_json(
    method: str,
    path: str,
    token: str,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    url = f"https://cursor.com{path}"
    headers = {
        "Accept": "*/*",
        "Cookie": f"WorkosCursorSessionToken={token}",
        "User-Agent": "context-cache-plugin/1.0",
    }
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        headers["Origin"] = "https://cursor.com"
        data = json.dumps(payload).encode("utf-8")

    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(request, timeout=10) as response:
        body = response.read().decode("utf-8")
        return json.loads(body) if body else {}


def get_identity(token: str) -> dict[str, Any]:
    return request_json("GET", "/api/auth/me", token)


def get_usage_summary(token: str) -> dict[str, Any]:
    return request_json("GET", "/api/usage-summary", token)


def get_filtered_events(
    token: str,
    *,
    page: int = 1,
    page_size: int = 100,
    start_ms: int | None = None,
    end_ms: int | None = None,
    user_id: int | None = None,
    team_id: int | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "page": page,
        "pageSize": page_size,
    }
    if start_ms is not None:
        payload["startDate"] = str(start_ms)
    if end_ms is not None:
        payload["endDate"] = str(end_ms)
    if user_id is not None:
        payload["userId"] = user_id
    if team_id is not None:
        payload["teamId"] = team_id

    return request_json(
        "POST",
        "/api/dashboard/get-filtered-usage-events",
        token,
        payload,
    )


def start_of_day_ms() -> int:
    now = datetime.now(timezone.utc)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return int(start.timestamp() * 1000)


def end_of_day_ms() -> int:
    now = datetime.now(timezone.utc)
    end = now.replace(hour=23, minute=59, second=59, microsecond=999000)
    return int(end.timestamp() * 1000)


def as_int(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def as_float(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def event_cost_cents(event: dict[str, Any]) -> float:
    charged = event.get("chargedCents")
    if charged is not None:
        return as_float(charged)

    token_usage = event.get("tokenUsage") or {}
    total_cents = token_usage.get("totalCents")
    if total_cents is not None:
        return as_float(total_cents) + as_float(event.get("cursorTokenFee"))

    usage_based = str(event.get("usageBasedCosts") or "").replace("$", "").strip()
    if usage_based:
        try:
            return float(usage_based) * 100.0
        except ValueError:
            return 0.0

    return 0.0


def summarize_events(events: list[dict[str, Any]]) -> dict[str, Any]:
    total_input = 0
    total_output = 0
    total_cache_read = 0
    total_cache_write = 0
    total_cost_cents = 0.0

    for event in events:
        token_usage = event.get("tokenUsage") or {}
        total_input += as_int(token_usage.get("inputTokens"))
        total_output += as_int(token_usage.get("outputTokens"))
        total_cache_read += as_int(token_usage.get("cacheReadTokens"))
        total_cache_write += as_int(token_usage.get("cacheWriteTokens"))
        total_cost_cents += event_cost_cents(event)

    return {
        "eventCount": len(events),
        "inputTokens": total_input,
        "outputTokens": total_output,
        "cacheReadTokens": total_cache_read,
        "cacheWriteTokens": total_cache_write,
        "costCents": round(total_cost_cents, 2),
        "costUsd": round(total_cost_cents / 100.0, 4),
    }


def summarize_last_event(event: dict[str, Any] | None) -> dict[str, Any] | None:
    if not event:
        return None

    token_usage = event.get("tokenUsage") or {}
    timestamp_ms = as_int(event.get("timestamp"))
    return {
        "timestampMs": timestamp_ms,
        "timestamp": datetime.fromtimestamp(timestamp_ms / 1000, timezone.utc).isoformat()
        if timestamp_ms
        else None,
        "model": event.get("model"),
        "inputTokens": as_int(token_usage.get("inputTokens")),
        "outputTokens": as_int(token_usage.get("outputTokens")),
        "cacheReadTokens": as_int(token_usage.get("cacheReadTokens")),
        "cacheWriteTokens": as_int(token_usage.get("cacheWriteTokens")),
        "costCents": round(event_cost_cents(event), 2),
        "costUsd": round(event_cost_cents(event) / 100.0, 4),
        "kind": event.get("kind"),
    }


def build_snapshot(config: dict[str, Any]) -> dict[str, Any]:
    token = normalize_token(str(config.get("sessionToken") or ""))
    if not token:
        raise ValueError("missing_session_token")

    identity = get_identity(token)
    summary = get_usage_summary(token)

    user_id = config.get("userId") or identity.get("id")
    team_id = config.get("teamId")

    latest_events = get_filtered_events(
        token,
        page=1,
        page_size=1,
        user_id=user_id,
        team_id=team_id,
    )
    events = latest_events.get("usageEventsDisplay") or []
    last_event = summarize_last_event(events[0] if events else None)

    today_events_response = get_filtered_events(
        token,
        page=1,
        page_size=100,
        start_ms=start_of_day_ms(),
        end_ms=end_of_day_ms(),
        user_id=user_id,
        team_id=team_id,
    )
    today_events = today_events_response.get("usageEventsDisplay") or []
    today_totals = summarize_events(today_events)

    individual = summary.get("individualUsage") or {}
    plan = individual.get("plan") or {}
    on_demand = individual.get("onDemand") or {}

    return {
        "fetchedAt": datetime.now(timezone.utc).isoformat(),
        "email": identity.get("email"),
        "userId": identity.get("id"),
        "billingCycleStart": summary.get("billingCycleStart"),
        "billingCycleEnd": summary.get("billingCycleEnd"),
        "membershipType": summary.get("membershipType"),
        "planUsed": plan.get("used"),
        "planLimit": plan.get("limit"),
        "planPercentUsed": plan.get("totalPercentUsed"),
        "onDemandUsedCents": on_demand.get("used"),
        "lastEvent": last_event,
        "today": today_totals,
        "source": "cursor-dashboard",
    }


def load_cache() -> dict[str, Any]:
    if not CACHE_PATH.is_file():
        return {}
    try:
        return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def save_cache(snapshot: dict[str, Any]) -> None:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
    CACHE_PATH.chmod(0o600)


def cache_age_seconds(snapshot: dict[str, Any]) -> float | None:
    fetched_at = snapshot.get("fetchedAt")
    if not fetched_at:
        return None
    try:
        fetched = datetime.fromisoformat(str(fetched_at).replace("Z", "+00:00"))
    except ValueError:
        return None
    return (datetime.now(timezone.utc) - fetched).total_seconds()


def get_snapshot(*, force_refresh: bool = False, cache_ttl: int = DEFAULT_CACHE_TTL_SECONDS) -> dict[str, Any]:
    config = load_config()
    if not config.get("sessionToken"):
        return {"error": "missing_session_token"}

    cached = load_cache()
    age = cache_age_seconds(cached)
    if not force_refresh and cached and age is not None and age < cache_ttl:
        cached["cacheAgeSeconds"] = round(age, 1)
        return cached

    try:
        snapshot = build_snapshot(config)
        save_cache(snapshot)
        snapshot["cacheAgeSeconds"] = 0
        return snapshot
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", errors="replace")
        failure = {
            "error": "dashboard_request_failed",
            "status": error.code,
            "message": body[:300],
        }
        if cached:
            cached["warning"] = failure
            cached["cacheAgeSeconds"] = age
            return cached
        return failure
    except Exception as error:  # noqa: BLE001 - surface dashboard failures to CLI
        failure = {"error": "dashboard_request_failed", "message": str(error)}
        if cached:
            cached["warning"] = failure
            cached["cacheAgeSeconds"] = age
            return cached
        return failure


def decode_jwt_sub(token: str) -> str:
    parts = token.split(".")
    if len(parts) < 2:
        return ""
    payload = parts[1] + "=" * (-len(parts[1]) % 4)
    try:
        decoded = json.loads(base64.urlsafe_b64decode(payload))
    except (json.JSONDecodeError, ValueError):
        return ""
    return str(decoded.get("sub") or "")


def jwt_to_session_token(jwt: str) -> str:
    sub = decode_jwt_sub(jwt)
    user_part = sub.split("|")[-1] if "|" in sub else sub
    if not user_part:
        raise ValueError("jwt_missing_sub")
    return normalize_token(f"{user_part}::{jwt}")


def get_state_db_paths() -> list[Path]:
    home = Path.home()
    candidates = [
        home / "Library/Application Support/Cursor/User/globalStorage/state.vscdb",
        home / ".config/Cursor/User/globalStorage/state.vscdb",
    ]
    appdata = os.environ.get("APPDATA")
    if appdata:
        candidates.append(Path(appdata) / "Cursor/User/globalStorage/state.vscdb")
    return [path for path in candidates if path.is_file()]


def read_access_token_from_db(db_path: Path) -> str | None:
    try:
        connection = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        row = connection.execute(
            "SELECT value FROM ItemTable WHERE key = 'cursorAuth/accessToken'"
        ).fetchone()
        connection.close()
    except sqlite3.Error:
        return None

    if not row or not row[0]:
        return None

    value = row[0]
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="replace")
    return str(value).strip() or None


def read_access_token_from_keychain() -> str | None:
    if platform.system() != "Darwin":
        return None

    try:
        result = subprocess.run(
            ["security", "find-generic-password", "-s", "cursor-access-token", "-w"],
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return None

    if result.returncode != 0:
        return None

    token = result.stdout.strip()
    return token or None


def auto_detect_session_token() -> dict[str, Any]:
    checked_paths: list[str] = []

    for db_path in get_state_db_paths():
        checked_paths.append(str(db_path))
        access_token = read_access_token_from_db(db_path)
        if not access_token:
            continue

        try:
            session_token = jwt_to_session_token(access_token)
            identity = get_identity(session_token)
            return {
                "sessionToken": session_token,
                "email": identity.get("email"),
                "userId": identity.get("id"),
                "authSource": "cursor-state-db",
                "dbPath": str(db_path),
            }
        except (urllib.error.HTTPError, urllib.error.URLError, ValueError, json.JSONDecodeError):
            continue

    keychain_token = read_access_token_from_keychain()
    if keychain_token:
        try:
            session_token = jwt_to_session_token(keychain_token)
            identity = get_identity(session_token)
            return {
                "sessionToken": session_token,
                "email": identity.get("email"),
                "userId": identity.get("id"),
                "authSource": "cursor-keychain",
            }
        except (urllib.error.HTTPError, urllib.error.URLError, ValueError, json.JSONDecodeError):
            pass

    return {
        "error": "auto_detect_failed",
        "message": "Could not read a valid Cursor session. Log in to Cursor IDE first.",
        "checkedPaths": checked_paths,
    }


def auto_connect(*, quiet: bool = False) -> dict[str, Any]:
    existing = load_config()
    if existing.get("sessionToken") and existing.get("email"):
        try:
            get_identity(str(existing["sessionToken"]))
            if not quiet:
                return {
                    "status": "already_connected",
                    "email": existing.get("email"),
                    "authSource": existing.get("authSource", "saved"),
                }
            return {"status": "already_connected"}
        except (urllib.error.HTTPError, urllib.error.URLError):
            pass

    detected = auto_detect_session_token()
    if detected.get("error"):
        return detected

    normalized = str(detected["sessionToken"])
    identity = get_identity(normalized)
    config = {
        "sessionToken": normalized,
        "email": identity.get("email"),
        "userId": identity.get("id"),
        "authSource": detected.get("authSource"),
        "autoTerminal": existing.get("autoTerminal", True),
        "configuredAt": datetime.now(timezone.utc).isoformat(),
    }
    if detected.get("dbPath"):
        config["dbPath"] = detected["dbPath"]

    save_config(config)
    snapshot = build_snapshot(config)
    save_cache(snapshot)

    result = {
        "status": "connected",
        "email": config.get("email"),
        "userId": config.get("userId"),
        "authSource": config.get("authSource"),
        "configPath": str(CONFIG_PATH),
        "lastEvent": snapshot.get("lastEvent"),
        "today": snapshot.get("today"),
    }
    return result


def configure_token(token: str, *, auth_source: str = "manual-cookie") -> dict[str, Any]:
    normalized = normalize_token(token)
    identity = get_identity(normalized)
    config = {
        "sessionToken": normalized,
        "email": identity.get("email"),
        "userId": identity.get("id"),
        "authSource": auth_source,
        "configuredAt": datetime.now(timezone.utc).isoformat(),
    }
    save_config(config)
    snapshot = build_snapshot(config)
    save_cache(snapshot)
    return {
        "status": "ok",
        "email": config.get("email"),
        "userId": config.get("userId"),
        "configPath": str(CONFIG_PATH),
        "lastEvent": snapshot.get("lastEvent"),
        "today": snapshot.get("today"),
    }


def fmt_tokens(value: int) -> str:
    if value >= 1_000_000:
        return f"{value / 1_000_000:.2f}M"
    if value >= 1_000:
        return f"{value / 1_000:.1f}K"
    return str(value)


def print_human(snapshot: dict[str, Any]) -> None:
    if snapshot.get("error") == "missing_session_token":
        print("Dashboard not connected.")
        print("Run command: connect-dashboard-usage")
        return

    if snapshot.get("error"):
        print(f"Dashboard error: {snapshot.get('message') or snapshot.get('error')}")
        return

    email = snapshot.get("email") or "user"
    print(f"Dashboard usage for {email}")

    last_event = snapshot.get("lastEvent")
    if last_event:
        print(
            "Last request: "
            f"{last_event.get('model')} | "
            f"in {fmt_tokens(last_event.get('inputTokens', 0))} | "
            f"out {fmt_tokens(last_event.get('outputTokens', 0))} | "
            f"${last_event.get('costUsd', 0):.4f}"
        )

    today = snapshot.get("today") or {}
    print(
        "Today: "
        f"{today.get('eventCount', 0)} events | "
        f"in {fmt_tokens(today.get('inputTokens', 0))} | "
        f"out {fmt_tokens(today.get('outputTokens', 0))} | "
        f"${today.get('costUsd', 0):.4f}"
    )

    if snapshot.get("onDemandUsedCents") is not None:
        print(f"Billing cycle on-demand: ${as_float(snapshot.get('onDemandUsedCents')) / 100:.2f}")

    if snapshot.get("planLimit") is not None:
        print(
            "Plan usage: "
            f"{snapshot.get('planUsed', 0)}/{snapshot.get('planLimit', 0)} "
            f"({snapshot.get('planPercentUsed', 0)}%)"
        )

    savings = snapshot.get("savings")
    if savings and int(savings.get("todaySavedTokens", 0)) > 0:
        print(
            "Cache savings (est.): "
            f"today ~{fmt_tokens(int(savings.get('todaySavedTokens', 0)))} "
            f"(~${float(savings.get('todaySavedUsd', 0)):.2f}) | "
            f"all-time ~{fmt_tokens(int(savings.get('totalSavedTokens', 0)))} "
            f"(~${float(savings.get('totalSavedUsd', 0)):.2f})"
        )


def format_terminal_usage_line(
    snapshot: dict[str, Any],
    hook_meta: dict[str, Any] | None = None,
    savings: dict[str, Any] | None = None,
) -> str:
    now = datetime.now().strftime("%H:%M:%S")
    hook_meta = hook_meta or {}
    status = hook_meta.get("status") or "completed"
    hook_model = hook_meta.get("model_id") or hook_meta.get("model")

    if snapshot.get("error") == "missing_session_token":
        return f"[{now}] not connected — run /connect-dashboard-usage"

    if snapshot.get("error"):
        message = snapshot.get("message") or snapshot.get("error")
        return f"[{now}] dashboard error — {message}"

    last_event = snapshot.get("lastEvent") or {}
    today = snapshot.get("today") or {}
    model = last_event.get("model") or hook_model or "unknown"
    last_in = fmt_tokens(int(last_event.get("inputTokens") or 0))
    last_out = fmt_tokens(int(last_event.get("outputTokens") or 0))
    last_cost = float(last_event.get("costUsd") or 0)
    today_cost = float(today.get("costUsd") or 0)
    today_events = int(today.get("eventCount") or 0)

    return (
        f"[{now}] {status} | {model} | "
        f"in {last_in} | out {last_out} | "
        f"last ${last_cost:.4f} | "
        f"today {today_events} req ${today_cost:.2f}"
        f"{_format_savings_suffix(savings)}"
    )


def _format_savings_suffix(savings: dict[str, Any] | None) -> str:
    if not savings:
        return ""

    try:
        from lib.savings_estimator import format_savings_fragment

        fragment = format_savings_fragment(savings, include_project=True)
        return f" | {fragment}" if fragment else ""
    except Exception:  # noqa: BLE001
        today_tokens = int((savings or {}).get("todaySavedTokens", 0))
        today_usd = float((savings or {}).get("todaySavedUsd", 0.0))
        if today_tokens <= 0:
            return ""
        return f" | cache saved ~{fmt_tokens(today_tokens)} (~${today_usd:.2f} today)"


def append_terminal_usage_line(line: str) -> None:
    TERMINAL_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with TERMINAL_LOG_PATH.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def notify_usage(line: str) -> None:
    config = load_config()
    if config.get("notifyOnUsage") is False:
        return

    system = platform.system()
    safe = line.replace("\\", "\\\\").replace('"', '\\"')
    duration_seconds = max(3, min(int(config.get("notifyDurationSeconds") or 12), 60))
    notify_style = str(config.get("notifyStyle") or "banner").lower()

    if system == "Darwin":
        if notify_style == "banner":
            command = [
                "osascript",
                "-e",
                f'display notification "{safe}" with title "Cursor usage"',
            ]
            subprocess.run(command, check=False)
            return

        subprocess.Popen(
            [
                "osascript",
                "-e",
                (
                    f'display alert "Cursor usage" message "{safe}" '
                    f"giving up after {duration_seconds}"
                ),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return

    if system == "Linux":
        duration_ms = duration_seconds * 1000
        subprocess.run(
            ["notify-send", "-t", str(duration_ms), "Cursor usage", line],
            check=False,
        )


def log_terminal_usage(hook_meta: dict[str, Any] | None = None) -> dict[str, Any]:
    hook_meta = hook_meta or {}
    savings: dict[str, Any] | None = None
    workspace_root = hook_meta.get("workspace_root") or hook_meta.get("workspaceRoot")

    if workspace_root:
        try:
            script_dir = Path(__file__).resolve().parent
            if str(script_dir) not in sys.path:
                sys.path.insert(0, str(script_dir))
            from lib.savings_estimator import get_savings_summary, record_prompt_savings

            savings = record_prompt_savings(
                Path(str(workspace_root)).resolve(),
                model=hook_meta.get("model_id") or hook_meta.get("model"),
            )
        except Exception:  # noqa: BLE001
            try:
                from lib.savings_estimator import get_savings_summary

                savings = get_savings_summary(Path(str(workspace_root)).resolve())
            except Exception:  # noqa: BLE001
                savings = None

    config = load_config()
    if not config.get("sessionToken"):
        auto_result = auto_connect(quiet=True)
        if auto_result.get("status") not in {"connected", "already_connected"}:
            line = format_terminal_usage_line({"error": "missing_session_token"}, hook_meta)
            append_terminal_usage_line(line)
            return {"status": "not_connected", "line": line}

    snapshot = get_snapshot(force_refresh=True)
    if savings:
        snapshot["savings"] = savings
    line = format_terminal_usage_line(snapshot, hook_meta, savings)
    append_terminal_usage_line(line)
    notify_usage(line)
    return {
        "status": "logged",
        "line": line,
        "logPath": str(TERMINAL_LOG_PATH),
        "email": snapshot.get("email"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch Cursor dashboard usage for the current user")
    parser.add_argument("--json", action="store_true", help="Print JSON output")
    parser.add_argument("--refresh", action="store_true", help="Bypass cache")
    parser.add_argument("--set-token", help="Save WorkosCursorSessionToken and validate it")
    parser.add_argument(
        "--auto-connect",
        action="store_true",
        help="Connect using the logged-in Cursor IDE session (no browser copy/paste)",
    )
    parser.add_argument("--quiet", action="store_true", help="Minimal output for hooks")
    parser.add_argument(
        "--log-terminal",
        action="store_true",
        help="Append a usage line to ~/.cursor/context-cache/terminal-usage.log",
    )
    args = parser.parse_args()

    if args.log_terminal:
        hook_meta: dict[str, Any] = {}
        if not sys.stdin.isatty():
            try:
                stdin_payload = sys.stdin.read().strip()
                if stdin_payload:
                    hook_meta = json.loads(stdin_payload)
            except json.JSONDecodeError:
                hook_meta = {}

        result = log_terminal_usage(hook_meta)
        if args.json:
            print(json.dumps(result))
        elif not args.quiet:
            print(result.get("line", ""))
        return 0

    if args.auto_connect:
        result = auto_connect(quiet=args.quiet)
        if args.json:
            print(json.dumps(result))
        elif not args.quiet:
            status = result.get("status")
            if status == "already_connected":
                print(f"Already connected as {result.get('email')}")
            elif status == "connected":
                print(f"Connected as {result.get('email')} via {result.get('authSource')}")
            else:
                print(result.get("message") or result.get("error"))
        elif result.get("status") not in {"connected", "already_connected"}:
            print(json.dumps(result), file=sys.stderr)
        return 0 if result.get("status") in {"connected", "already_connected"} else 1

    if args.set_token:
        result = configure_token(args.set_token)
        if args.json:
            print(json.dumps(result))
        else:
            print(f"Configured dashboard token for {result.get('email')}")
            print(f"Config: {result.get('configPath')}")
        return 0

    snapshot = get_snapshot(force_refresh=args.refresh)
    if args.json:
        print(json.dumps(snapshot))
    else:
        print_human(snapshot)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
