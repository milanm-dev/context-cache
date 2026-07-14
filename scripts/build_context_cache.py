#!/usr/bin/env python3
"""Build or refresh the project context cache with dynamic per-project analysis."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from lib.project_analyzer import (  # noqa: E402
    analyze_project,
    rank_source_files,
    should_ignore,
)


def read_text_head(path: Path, max_lines: int) -> str:
    if not path.is_file():
        return ""
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    return "\n".join(lines[:max_lines])


def collect_tree(
    root: Path,
    relative_to: Path,
    *,
    depth: int = 0,
    max_depth: int,
    max_entries: int,
    entries: list[str] | None = None,
) -> list[str]:
    if entries is None:
        entries = []
    if depth > max_depth or len(entries) >= max_entries:
        return entries

    try:
        children = sorted(root.iterdir(), key=lambda item: (not item.is_dir(), item.name.lower()))
    except OSError:
        return entries

    for child in children:
        if child.name.startswith(".") and child.name not in {".cursorrules"}:
            if child.is_dir():
                continue
        if should_ignore(child.relative_to(relative_to)):
            continue

        rel = child.relative_to(relative_to).as_posix()
        prefix = "  " * depth
        if child.is_dir():
            entries.append(f"{prefix}{rel}/")
            if len(entries) < max_entries:
                collect_tree(
                    child,
                    relative_to,
                    depth=depth + 1,
                    max_depth=max_depth,
                    max_entries=max_entries,
                    entries=entries,
                )
        else:
            entries.append(f"{prefix}{rel}")
        if len(entries) >= max_entries:
            break

    return entries


def summarize_package_json(path: Path) -> str:
    if not path.is_file():
        return ""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return ""

    name = data.get("name", "unknown")
    scripts = sorted((data.get("scripts") or {}).keys())
    deps = sorted((data.get("dependencies") or {}).keys())
    dev_deps = sorted((data.get("devDependencies") or {}).keys())

    lines = [f"Package: {name}"]
    if scripts:
        lines.append(f"Scripts: {', '.join(scripts[:25])}")
    if deps:
        lines.append(f"Dependencies ({len(deps)}): {', '.join(deps[:30])}")
    if dev_deps:
        lines.append(f"Dev dependencies ({len(dev_deps)}): {', '.join(dev_deps[:30])}")
    return "\n".join(lines)


def build_architecture_section(policy) -> str:
    lines = [
        "# Detected Project Architecture",
        "",
        f"Project type: **{policy.project_type}**",
        f"Source files scanned: **{policy.source_file_count}**",
    ]
    if policy.frameworks:
        lines.append(f"Frameworks: {', '.join(policy.frameworks)}")
    if policy.key_directories:
        lines.extend(["", "## Key directories", ""])
        for directory in policy.key_directories:
            lines.append(f"- `{directory}/`")
    if policy.entry_points:
        lines.extend(["", "## Entry points", ""])
        for entry in policy.entry_points:
            lines.append(f"- `{entry}`")
    if policy.config_files:
        lines.extend(["", "## Config files", ""])
        for config in policy.config_files[:20]:
            lines.append(f"- `{config}`")
    lines.append("")
    return "\n".join(lines)


def build_summary(workspace_root: Path, policy) -> str:
    lines: list[str] = [
        "# Cached Project Context",
        "",
        f"Workspace: {workspace_root}",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        f"Project type: {policy.project_type}",
        "",
        "Use this cached overview before exploring the full repository.",
        "Only open additional files when the task requires specific implementation details.",
        "",
    ]

    package_summary = summarize_package_json(workspace_root / "package.json")
    if package_summary:
        lines.extend(["## Package", "", package_summary, ""])

    readme = read_text_head(workspace_root / "README.md", policy.readme_max_lines)
    if readme:
        lines.extend(["## README (excerpt)", "", readme, ""])

    for rules_name in (".cursorrules", "AGENTS.md", "CLAUDE.md"):
        rules = read_text_head(workspace_root / rules_name, policy.excerpt_max_lines)
        if rules:
            lines.extend([f"## {rules_name} (excerpt)", "", rules, ""])

    if policy.key_directories:
        lines.extend(["## Key Directories", ""])
        for directory in policy.key_directories:
            lines.append(f"- `{directory}/`")
        lines.append("")

    tree = collect_tree(
        workspace_root,
        workspace_root,
        max_depth=policy.tree_max_depth,
        max_entries=policy.tree_max_entries,
    )
    if tree:
        lines.extend(
            [
                f"## Directory Tree (depth {policy.tree_max_depth})",
                "",
                *tree,
                "",
            ]
        )

    for directory in policy.key_directories[:4]:
        dir_path = workspace_root / directory
        if not dir_path.is_dir():
            continue
        dir_tree = collect_tree(
            dir_path,
            workspace_root,
            max_depth=min(2, policy.tree_max_depth - 1),
            max_entries=min(120, policy.tree_max_entries // 3),
        )
        if dir_tree:
            lines.extend([f"## {directory}/ Tree", "", *dir_tree, ""])

    ranked = rank_source_files(workspace_root, policy)
    excerpt_budget = policy.excerpt_max_files
    for _, path in ranked[:excerpt_budget]:
        rel = path.relative_to(workspace_root).as_posix()
        if rel in {".cursorrules", "AGENTS.md", "CLAUDE.md", "README.md"}:
            continue
        if path.name == "package.json":
            continue
        content = read_text_head(path, policy.excerpt_max_lines)
        if not content.strip():
            continue
        lines.extend([f"## File excerpt: `{rel}`", "", "```", content, "```", ""])

    return "\n".join(lines).strip() + "\n"


def build_file_index(workspace_root: Path, policy) -> dict:
    ranked = rank_source_files(workspace_root, policy)
    files: list[dict] = []

    for score, path in ranked:
        if len(files) >= policy.file_index_max_files:
            break
        rel = path.relative_to(workspace_root)
        try:
            stat = path.stat()
        except OSError:
            continue
        files.append(
            {
                "path": rel.as_posix(),
                "size": stat.st_size,
                "priority": score,
                "modifiedAt": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
            }
        )

    files.sort(key=lambda item: (-item["priority"], item["path"]))
    return {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "fileCount": len(files),
        "files": files,
    }


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: build_context_cache.py <workspace_root>", file=sys.stderr)
        return 1

    workspace_root = Path(sys.argv[1]).resolve()
    if not workspace_root.is_dir():
        print(f"Workspace not found: {workspace_root}", file=sys.stderr)
        return 1

    cache_dir = workspace_root / ".cursor" / "context-cache"
    cache_dir.mkdir(parents=True, exist_ok=True)

    policy = analyze_project(workspace_root, cache_dir)
    summary = build_summary(workspace_root, policy)
    architecture = build_architecture_section(policy)
    file_index = build_file_index(workspace_root, policy)

    if len(summary) > policy.inject_max_chars:
        summary = summary[: policy.inject_max_chars] + "\n\n[... truncated during build ...]\n"

    manifest = {
        "version": 2,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "workspaceRoot": str(workspace_root),
        "summaryChars": len(summary),
        "fileCount": file_index["fileCount"],
        "projectType": policy.project_type,
        "injectMaxChars": policy.inject_max_chars,
        "sourceFileCount": policy.source_file_count,
        "plugin": "context-cache",
    }

    (cache_dir / "cache-policy.json").write_text(
        json.dumps(policy.to_dict(), indent=2) + "\n",
        encoding="utf-8",
    )
    (cache_dir / "summary.md").write_text(summary, encoding="utf-8")
    (cache_dir / "architecture.md").write_text(architecture, encoding="utf-8")
    (cache_dir / "file-index.json").write_text(
        json.dumps(file_index, indent=2),
        encoding="utf-8",
    )
    (cache_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8",
    )

    print(
        json.dumps(
            {
                "status": "ok",
                "cacheDir": str(cache_dir),
                "summaryChars": len(summary),
                "projectType": policy.project_type,
                "injectMaxChars": policy.inject_max_chars,
                "fileCount": file_index["fileCount"],
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
