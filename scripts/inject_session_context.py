#!/usr/bin/env python3
"""Build sessionStart additional_context and record estimated cache savings."""

from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from lib.savings_estimator import record_session_inject  # noqa: E402


def build_context(
    summary_path: Path,
    architecture_path: Path,
    max_chars: int,
) -> str:
    summary = summary_path.read_text(encoding="utf-8")
    architecture = ""
    if architecture_path.is_file():
        architecture = architecture_path.read_text(encoding="utf-8").strip()

    combined = summary
    if architecture:
        combined = f"{architecture}\n\n---\n\n{summary}"

    if len(combined) > max_chars:
        combined = combined[:max_chars] + "\n\n[... truncated cached context ...]"

    return (
        "## Cached Codebase Context (context-cache plugin)\n\n"
        "This summary was auto-built for this project to reduce token usage. "
        "Prefer it over broad repository exploration. Only read additional files "
        "when the task needs specific implementation details.\n\n"
        + combined
    )


def main() -> int:
    if len(sys.argv) < 6:
        print(
            "Usage: inject_session_context.py <summary> <max_chars> <architecture> "
            "<workspace_root> <payload_json>",
            file=sys.stderr,
        )
        return 1

    summary_path = Path(sys.argv[1])
    max_chars = int(sys.argv[2])
    architecture_path = Path(sys.argv[3])
    workspace_root = Path(sys.argv[4]).resolve()
    payload = json.loads(sys.argv[5]) if sys.argv[5] else {}

    context = build_context(summary_path, architecture_path, max_chars)
    print(json.dumps({"additional_context": context}))

    try:
        record_session_inject(
            workspace_root,
            inject_chars=len(context),
            conversation_id=payload.get("conversation_id"),
            model=payload.get("model_id") or payload.get("model"),
        )
    except Exception:  # noqa: BLE001 - never block sessionStart on savings tracking
        pass

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
