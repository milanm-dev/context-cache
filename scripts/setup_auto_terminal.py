#!/usr/bin/env python3
"""Install or remove the auto-start usage monitor VS Code/Cursor task."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
from lib.plugin_root import get_plugin_root, persist_plugin_root  # noqa: E402

PLUGIN_CONFIG = Path.home() / ".cursor" / "context-cache" / "config.json"
TASK_LABEL = "context-cache: usage monitor"
TASK_DETAIL = "Managed by context-cache plugin. Shows dashboard usage after each Agent prompt."
PLUGIN_ROOT = get_plugin_root()
START_SCRIPT = PLUGIN_ROOT / "scripts" / "start-usage-terminal.sh"


def load_json(path: Path, default: dict[str, Any]) -> dict[str, Any]:
    if not path.is_file():
        return default.copy()
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default.copy()


def save_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def build_task() -> dict[str, Any]:
    return {
        "label": TASK_LABEL,
        "detail": TASK_DETAIL,
        "type": "shell",
        "command": str(START_SCRIPT),
        "isBackground": True,
        "problemMatcher": [],
        "runOptions": {"runOn": "folderOpen"},
        "presentation": {
            "reveal": "always",
            "panel": "dedicated",
            "focus": False,
            "showReuseMessage": False,
        },
    }


def merge_tasks_file(tasks_path: Path) -> dict[str, Any]:
    data = load_json(tasks_path, {"version": "2.0.0", "tasks": []})
    tasks = data.get("tasks")
    if not isinstance(tasks, list):
        tasks = []

    task = build_task()
    filtered = [
        existing
        for existing in tasks
        if not (
            isinstance(existing, dict)
            and existing.get("label") == TASK_LABEL
        )
    ]
    filtered.append(task)
    data["version"] = "2.0.0"
    data["tasks"] = filtered
    save_json(tasks_path, data)
    return {"tasksPath": str(tasks_path), "taskLabel": TASK_LABEL}


def merge_workspace_settings(settings_path: Path) -> dict[str, Any]:
    data = load_json(settings_path, {})
    data["task.allowAutomaticTasks"] = "on"
    save_json(settings_path, data)
    return {"settingsPath": str(settings_path)}


def remove_task(tasks_path: Path) -> dict[str, Any]:
    if not tasks_path.is_file():
        return {"removed": False, "reason": "tasks_file_missing"}

    data = load_json(tasks_path, {"version": "2.0.0", "tasks": []})
    tasks = data.get("tasks")
    if not isinstance(tasks, list):
        return {"removed": False, "reason": "invalid_tasks_file"}

    filtered = [
        task
        for task in tasks
        if not (isinstance(task, dict) and task.get("label") == TASK_LABEL)
    ]
    if len(filtered) == len(tasks):
        return {"removed": False, "reason": "task_not_found"}

    data["tasks"] = filtered
    save_json(tasks_path, data)
    return {"removed": True, "tasksPath": str(tasks_path)}


def set_plugin_auto_terminal(enabled: bool) -> None:
    config = load_json(PLUGIN_CONFIG, {})
    config["autoTerminal"] = enabled
    save_json(PLUGIN_CONFIG, config)
    PLUGIN_CONFIG.chmod(0o600)


def install(workspace_root: Path) -> dict[str, Any]:
    persist_plugin_root(PLUGIN_ROOT)
    if not START_SCRIPT.is_file():
        raise FileNotFoundError(f"Missing start script: {START_SCRIPT}")

    vscode_dir = workspace_root / ".vscode"
    tasks_result = merge_tasks_file(vscode_dir / "tasks.json")
    settings_result = merge_workspace_settings(vscode_dir / "settings.json")
    set_plugin_auto_terminal(True)

    return {
        "status": "installed",
        "workspace": str(workspace_root),
        **tasks_result,
        **settings_result,
    }


def uninstall(workspace_root: Path) -> dict[str, Any]:
    removed = remove_task(workspace_root / ".vscode" / "tasks.json")
    set_plugin_auto_terminal(False)
    return {"status": "uninstalled", **removed}


def main() -> int:
    parser = argparse.ArgumentParser(description="Setup auto usage terminal task")
    parser.add_argument("workspace_root", nargs="?", default=".", help="Workspace root path")
    parser.add_argument("--uninstall", action="store_true", help="Remove auto terminal task")
    parser.add_argument("--json", action="store_true", help="Print JSON result")
    args = parser.parse_args()

    workspace_root = Path(args.workspace_root).resolve()
    if not workspace_root.is_dir():
        print(f"Workspace not found: {workspace_root}", file=sys.stderr)
        return 1

    result = uninstall(workspace_root) if args.uninstall else install(workspace_root)

    if args.json:
        print(json.dumps(result))
    elif args.uninstall:
        print("Removed auto usage terminal task.")
    else:
        print("Installed auto usage terminal task.")
        print(f"Workspace: {workspace_root}")
        print("Reload the window or reopen the folder to start the monitor tab.")
        print("If prompted, choose Allow Automatic Tasks in Folder.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
