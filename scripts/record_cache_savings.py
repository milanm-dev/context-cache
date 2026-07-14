#!/usr/bin/env python3
"""CLI for recording and reporting context-cache savings."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from lib.savings_estimator import (  # noqa: E402
    format_savings_fragment,
    get_savings_summary,
    record_prompt_savings,
    record_session_inject,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Context-cache savings tracker")
    subparsers = parser.add_subparsers(dest="command", required=True)

    session_parser = subparsers.add_parser("record-session")
    session_parser.add_argument("workspace_root")
    session_parser.add_argument("--inject-chars", type=int, required=True)
    session_parser.add_argument("--conversation-id")
    session_parser.add_argument("--model")

    prompt_parser = subparsers.add_parser("record-prompt")
    prompt_parser.add_argument("workspace_root")
    prompt_parser.add_argument("--model")

    summary_parser = subparsers.add_parser("summary")
    summary_parser.add_argument("workspace_root", nargs="?")
    summary_parser.add_argument("--fragment", action="store_true")

    args = parser.parse_args()

    if args.command == "record-session":
        workspace = Path(args.workspace_root).resolve()
        result = record_session_inject(
            workspace,
            inject_chars=args.inject_chars,
            conversation_id=args.conversation_id,
            model=args.model,
        )
        print(json.dumps(result))
        return 0

    if args.command == "record-prompt":
        workspace = Path(args.workspace_root).resolve()
        result = record_prompt_savings(workspace, model=args.model)
        print(json.dumps(result))
        return 0

    workspace = Path(args.workspace_root).resolve() if args.workspace_root else None
    summary = get_savings_summary(workspace)
    if args.fragment:
        print(format_savings_fragment(summary, include_project=workspace is not None))
    else:
        print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
