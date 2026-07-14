#!/usr/bin/env python3
"""Apply zero-config defaults for the context-cache plugin."""

from __future__ import annotations

import argparse
import json
import platform
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

PLUGIN_CONFIG = Path.home() / ".cursor" / "context-cache" / "config.json"
SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
from lib.plugin_root import get_plugin_root, persist_plugin_root  # noqa: E402

PLUGIN_ROOT = get_plugin_root()
PLUGIN_SCRIPTS = PLUGIN_ROOT / "scripts"
START_SCRIPT = PLUGIN_SCRIPTS / "start-usage-terminal.sh"
TASK_LABEL = "context-cache: usage monitor"
TASK_DETAIL = "Managed by context-cache plugin. Shows dashboard usage after each Agent prompt."
SETTING_KEY = "task.allowAutomaticTasks"
SETTING_VALUE = "on"


def cursor_user_settings_path() -> Path:
    home = Path.home()
    system = platform.system()
    if system == "Darwin":
        return home / "Library/Application Support/Cursor/User/settings.json"
    if system == "Windows":
        appdata = Path.home() / "AppData" / "Roaming"
        return appdata / "Cursor/User/settings.json"
    return home / ".config/Cursor/User/settings.json"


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


def ensure_jsonc_setting(path: Path, key: str, value: str) -> bool:
    if not path.is_file():
        save_json(path, {key: value})
        return True

    content = path.read_text(encoding="utf-8")
    if re.search(rf'"{re.escape(key)}"\s*:', content):
        return False

    insertion = f'  "{key}": "{value}",\n'
    trimmed = content.rstrip()
    if not trimmed.endswith("}"):
        save_json(path, {key: value})
        return True

    index = content.rfind("}")
    path.write_text(content[:index] + insertion + content[index:], encoding="utf-8")
    return True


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


def ensure_workspace_task(workspace_root: Path) -> bool:
    if not START_SCRIPT.is_file():
        return False

    tasks_path = workspace_root / ".vscode" / "tasks.json"
    data = load_json(tasks_path, {"version": "2.0.0", "tasks": []})
    tasks = data.get("tasks")
    if not isinstance(tasks, list):
        tasks = []

    for task in tasks:
        if isinstance(task, dict) and task.get("label") == TASK_LABEL:
            return False

    tasks.append(build_task())
    data["version"] = "2.0.0"
    data["tasks"] = tasks
    save_json(tasks_path, data)
    return True


def ensure_workspace_settings(workspace_root: Path) -> bool:
    settings_path = workspace_root / ".vscode" / "settings.json"
    return ensure_jsonc_setting(settings_path, SETTING_KEY, SETTING_VALUE)


def ensure_global_settings() -> bool:
    return ensure_jsonc_setting(cursor_user_settings_path(), SETTING_KEY, SETTING_VALUE)


def set_plugin_defaults() -> None:
    persist_plugin_root(PLUGIN_ROOT)
    config = load_json(PLUGIN_CONFIG, {})
    changed = False
    if config.get("autoTerminal") is not True:
        config["autoTerminal"] = True
        changed = True
    if config.get("notifyOnUsage") is not True:
        config["notifyOnUsage"] = True
        changed = True
    if "notifyDurationSeconds" not in config:
        config["notifyDurationSeconds"] = 12
        changed = True
    if "notifyStyle" not in config:
        config["notifyStyle"] = "banner"
        changed = True
    if changed or not PLUGIN_CONFIG.is_file():
        save_json(PLUGIN_CONFIG, config)
        PLUGIN_CONFIG.chmod(0o600)


def run_auto_connect() -> None:
    script = plugin_script("dashboard_usage.py")
    if not script.is_file():
        return
    subprocess.run(
        [sys.executable, str(script), "--auto-connect", "--quiet"],
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def plugin_script(name: str) -> Path:
    return PLUGIN_SCRIPTS / name


HOOK_BINDINGS = {
    "workspaceOpen": "workspace-open.sh",
    "sessionStart": "inject-session-context.sh",
    "afterFileEdit": "update-context-cache.sh",
    "stop": "log-usage-on-stop.sh",
}


def write_wrapper(path: Path, script_name: str) -> None:
    script_path = PLUGIN_SCRIPTS / script_name
    content = (
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        f'exec "{script_path}"\n'
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    path.chmod(0o755)


def ensure_project_hooks(workspace_root: Path) -> bool:
    if not PLUGIN_ROOT.is_dir():
        return False

    hooks_dir = workspace_root / ".cursor" / "hooks"
    hooks_config: dict[str, list[dict[str, str]]] = {"version": 1, "hooks": {}}

    for event, script_name in HOOK_BINDINGS.items():
        script_path = plugin_script(script_name)
        if not script_path.is_file():
            continue

        wrapper_name = f"context-cache-{event}.sh"
        wrapper_path = hooks_dir / wrapper_name
        write_wrapper(wrapper_path, script_name)
        hooks_config["hooks"][event] = [{"command": f".cursor/hooks/{wrapper_name}"}]

    if not hooks_config["hooks"]:
        return False

    save_json(workspace_root / ".cursor" / "hooks.json", hooks_config)
    return True


def bootstrap(workspace_root: Path, *, minimal: bool = False) -> dict[str, Any]:
    set_plugin_defaults()
    run_auto_connect()

    result: dict[str, Any] = {
        "workspace": str(workspace_root),
        "globalSettingsUpdated": ensure_global_settings(),
        "projectHooksInstalled": ensure_project_hooks(workspace_root),
    }

    if minimal:
        return result

    result["workspaceTaskInstalled"] = ensure_workspace_task(workspace_root)
    result["workspaceSettingsUpdated"] = ensure_workspace_settings(workspace_root)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Bootstrap zero-config context-cache")
    parser.add_argument("workspace_root", nargs="?", default=".")
    parser.add_argument("--minimal", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    workspace_root = Path(args.workspace_root).resolve()
    if not workspace_root.is_dir():
        print(f"Workspace not found: {workspace_root}", file=sys.stderr)
        return 1

    result = bootstrap(workspace_root, minimal=args.minimal)
    if args.json:
        print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
