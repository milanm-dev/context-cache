"""Resolve the installed context-cache plugin root for local and marketplace installs."""

from __future__ import annotations

import json
from pathlib import Path

GLOBAL_CONFIG = Path.home() / ".cursor" / "context-cache" / "config.json"


def get_plugin_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent


def get_plugin_scripts() -> Path:
    return get_plugin_root() / "scripts"


def read_saved_plugin_root() -> Path | None:
    if not GLOBAL_CONFIG.is_file():
        return None
    try:
        data = json.loads(GLOBAL_CONFIG.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    value = data.get("pluginRoot")
    if not value:
        return None
    path = Path(str(value))
    if (path / ".cursor-plugin" / "plugin.json").is_file():
        return path
    return None


def resolve_plugin_root() -> Path:
    saved = read_saved_plugin_root()
    if saved is not None:
        return saved
    return get_plugin_root()


def persist_plugin_root(path: Path | None = None) -> Path:
    root = path or get_plugin_root()
    GLOBAL_CONFIG.parent.mkdir(parents=True, exist_ok=True)

    config: dict[str, object] = {}
    if GLOBAL_CONFIG.is_file():
        try:
            loaded = json.loads(GLOBAL_CONFIG.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                config = loaded
        except (OSError, json.JSONDecodeError):
            config = {}

    config["pluginRoot"] = str(root)
    GLOBAL_CONFIG.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    GLOBAL_CONFIG.chmod(0o600)
    return root
