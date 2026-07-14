#!/usr/bin/env python3
"""Print the installed context-cache plugin root path."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from lib.plugin_root import persist_plugin_root, resolve_plugin_root  # noqa: E402


def main() -> int:
    root = persist_plugin_root(resolve_plugin_root())
    print(root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
