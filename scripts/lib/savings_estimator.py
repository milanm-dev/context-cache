"""Estimate and track context-cache token and cost savings (heuristic)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

CHARS_PER_TOKEN = 4
GLOBAL_SAVINGS_PATH = Path.home() / ".cursor" / "context-cache" / "savings.json"
PRICING_PATH = Path(__file__).resolve().parent / "model-pricing.json"


def load_json(path: Path, default: dict[str, Any] | None = None) -> dict[str, Any]:
    if default is None:
        default = {}
    if not path.is_file():
        return default.copy()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else default.copy()
    except (OSError, json.JSONDecodeError):
        return default.copy()


def save_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    path.chmod(0o600)


def today_key() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def chars_to_tokens(chars: int) -> int:
    return max(0, int(chars) // CHARS_PER_TOKEN)


def load_pricing() -> dict[str, Any]:
    return load_json(PRICING_PATH, {"default": {"inputPerMillion": 3.0}})


def pick_pricing(model: str | None) -> dict[str, float]:
    pricing = load_pricing()
    model_key = (model or "").lower()
    models = pricing.get("models") or {}
    for key, rates in models.items():
        if key in model_key:
            return {
                "inputPerMillion": float(rates.get("inputPerMillion", 3.0)),
            }
    default = pricing.get("default") or {}
    return {"inputPerMillion": float(default.get("inputPerMillion", 3.0))}


def tokens_to_usd(tokens: int, model: str | None = None) -> float:
    rates = pick_pricing(model)
    return round((tokens / 1_000_000.0) * rates["inputPerMillion"], 4)


def read_project_manifest(workspace_root: Path) -> dict[str, Any]:
    manifest_path = workspace_root / ".cursor" / "context-cache" / "manifest.json"
    return load_json(manifest_path)


def estimate_exploration_without_cache(source_file_count: int) -> int:
    likely_files = min(25, max(4, int(source_file_count * 0.07)))
    tokens_per_file = 1400
    return likely_files * tokens_per_file


def estimate_session_savings(injected_tokens: int, source_file_count: int) -> int:
    avoided = estimate_exploration_without_cache(source_file_count)
    return max(0, avoided - injected_tokens)


def estimate_prompt_savings(injected_tokens: int, source_file_count: int) -> int:
    base = min(3500, int(injected_tokens * 0.12) + 800)
    if source_file_count > 200:
        base += 500
    if source_file_count > 500:
        base += 400
    return base


def empty_savings() -> dict[str, Any]:
    return {
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "today": today_key(),
        "todaySavedTokens": 0,
        "todaySavedUsd": 0.0,
        "totalSavedTokens": 0,
        "totalSavedUsd": 0.0,
        "sessionIds": [],
        "projects": {},
    }


def reset_today_if_needed(data: dict[str, Any]) -> dict[str, Any]:
    current_day = today_key()
    if data.get("today") != current_day:
        data["today"] = current_day
        data["todaySavedTokens"] = 0
        data["todaySavedUsd"] = 0.0
        data["sessionIds"] = []
        for project in (data.get("projects") or {}).values():
            if isinstance(project, dict):
                project["todaySavedTokens"] = 0
                project["todaySavedUsd"] = 0.0
    return data


def get_project_entry(data: dict[str, Any], workspace_root: str) -> dict[str, Any]:
    projects = data.setdefault("projects", {})
    entry = projects.get(workspace_root)
    if not isinstance(entry, dict):
        entry = {
            "todaySavedTokens": 0,
            "todaySavedUsd": 0.0,
            "totalSavedTokens": 0,
            "totalSavedUsd": 0.0,
            "lastInjectTokens": 0,
            "sessionsRecorded": 0,
        }
        projects[workspace_root] = entry
    return entry


def add_savings(
    data: dict[str, Any],
    *,
    workspace_root: str,
    tokens: int,
    usd: float,
) -> None:
    data["todaySavedTokens"] = int(data.get("todaySavedTokens", 0)) + tokens
    data["todaySavedUsd"] = round(float(data.get("todaySavedUsd", 0.0)) + usd, 4)
    data["totalSavedTokens"] = int(data.get("totalSavedTokens", 0)) + tokens
    data["totalSavedUsd"] = round(float(data.get("totalSavedUsd", 0.0)) + usd, 4)
    data["updatedAt"] = datetime.now(timezone.utc).isoformat()

    project = get_project_entry(data, workspace_root)
    project["todaySavedTokens"] = int(project.get("todaySavedTokens", 0)) + tokens
    project["todaySavedUsd"] = round(float(project.get("todaySavedUsd", 0.0)) + usd, 4)
    project["totalSavedTokens"] = int(project.get("totalSavedTokens", 0)) + tokens
    project["totalSavedUsd"] = round(float(project.get("totalSavedUsd", 0.0)) + usd, 4)


def load_savings() -> dict[str, Any]:
    data = load_json(GLOBAL_SAVINGS_PATH, empty_savings())
    return reset_today_if_needed(data)


def save_savings(data: dict[str, Any]) -> None:
    save_json(GLOBAL_SAVINGS_PATH, data)


def record_session_inject(
    workspace_root: Path,
    *,
    inject_chars: int,
    conversation_id: str | None = None,
    model: str | None = None,
) -> dict[str, Any]:
    workspace = str(workspace_root.resolve())
    manifest = read_project_manifest(workspace_root)
    source_count = int(manifest.get("sourceFileCount") or manifest.get("fileCount") or 0)
    injected_tokens = chars_to_tokens(inject_chars)

    data = load_savings()
    session_key = conversation_id or f"session:{workspace}:{injected_tokens}"

    if session_key in (data.get("sessionIds") or []):
        return get_savings_summary(workspace_root)

    session_saved = estimate_session_savings(injected_tokens, source_count)
    session_usd = tokens_to_usd(session_saved, model)

    add_savings(data, workspace_root=workspace, tokens=session_saved, usd=session_usd)

    session_ids = list(data.get("sessionIds") or [])
    session_ids.append(session_key)
    data["sessionIds"] = session_ids[-200:]

    project = get_project_entry(data, workspace)
    project["lastInjectTokens"] = injected_tokens
    project["sessionsRecorded"] = int(project.get("sessionsRecorded", 0)) + 1

    save_savings(data)

    return {
        "event": "session_inject",
        "injectedTokens": injected_tokens,
        "sessionSavedTokens": session_saved,
        "sessionSavedUsd": session_usd,
        **get_savings_summary(workspace_root),
    }


def record_prompt_savings(
    workspace_root: Path,
    *,
    model: str | None = None,
) -> dict[str, Any]:
    workspace = str(workspace_root.resolve())
    manifest = read_project_manifest(workspace_root)
    source_count = int(manifest.get("sourceFileCount") or manifest.get("fileCount") or 0)
    summary_chars = int(manifest.get("summaryChars") or 0)
    injected_tokens = chars_to_tokens(summary_chars)

    prompt_saved = estimate_prompt_savings(injected_tokens, source_count)
    prompt_usd = tokens_to_usd(prompt_saved, model)

    data = load_savings()
    add_savings(data, workspace_root=workspace, tokens=prompt_saved, usd=prompt_usd)
    save_savings(data)

    return {
        "event": "prompt",
        "promptSavedTokens": prompt_saved,
        "promptSavedUsd": prompt_usd,
        **get_savings_summary(workspace_root),
    }


def get_savings_summary(workspace_root: Path | None = None) -> dict[str, Any]:
    data = load_savings()
    summary: dict[str, Any] = {
        "todaySavedTokens": int(data.get("todaySavedTokens", 0)),
        "todaySavedUsd": float(data.get("todaySavedUsd", 0.0)),
        "totalSavedTokens": int(data.get("totalSavedTokens", 0)),
        "totalSavedUsd": float(data.get("totalSavedUsd", 0.0)),
    }

    if workspace_root is not None:
        workspace = str(workspace_root.resolve())
        project = (data.get("projects") or {}).get(workspace) or {}
        summary["projectTodaySavedTokens"] = int(project.get("todaySavedTokens", 0))
        summary["projectTodaySavedUsd"] = float(project.get("todaySavedUsd", 0.0))
        summary["projectTotalSavedTokens"] = int(project.get("totalSavedTokens", 0))
        summary["projectTotalSavedUsd"] = float(project.get("totalSavedUsd", 0.0))

    return summary


def fmt_tokens(value: int) -> str:
    if value >= 1_000_000:
        return f"{value / 1_000_000:.2f}M"
    if value >= 1_000:
        return f"{value / 1_000:.1f}K"
    return str(value)


def format_savings_fragment(
    summary: dict[str, Any],
    *,
    include_project: bool = False,
) -> str:
    today_tokens = int(summary.get("todaySavedTokens", 0))
    today_usd = float(summary.get("todaySavedUsd", 0.0))

    if today_tokens <= 0 and today_usd <= 0:
        return ""

    parts = [f"saved ~{fmt_tokens(today_tokens)} (~${today_usd:.2f} today)"]

    if include_project:
        project_tokens = int(summary.get("projectTodaySavedTokens", 0))
        project_usd = float(summary.get("projectTodaySavedUsd", 0.0))
        if project_tokens > 0:
            parts.append(f"project ~{fmt_tokens(project_tokens)} (~${project_usd:.2f})")

    total_tokens = int(summary.get("totalSavedTokens", 0))
    total_usd = float(summary.get("totalSavedUsd", 0.0))
    if total_tokens > today_tokens:
        parts.append(f"all-time ~{fmt_tokens(total_tokens)} (~${total_usd:.2f})")

    return "cache " + " | ".join(parts)
