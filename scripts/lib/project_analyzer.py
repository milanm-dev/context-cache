"""Detect project structure and compute dynamic cache policy for any repository."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

IGNORE_DIRS = {
    ".git",
    ".cursor",
    "node_modules",
    "dist",
    "build",
    "coverage",
    ".next",
    "vendor",
    "__pycache__",
    ".turbo",
    ".venv",
    "venv",
    "target",
    "out",
    ".idea",
    ".vscode",
}

SOURCE_EXTENSIONS = {
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".py",
    ".go",
    ".java",
    ".kt",
    ".rs",
    ".vue",
    ".svelte",
    ".scss",
    ".css",
    ".json",
    ".md",
    ".yaml",
    ".yml",
    ".toml",
    ".sql",
    ".graphql",
    ".proto",
}

CONFIG_FILES = {
    "package.json",
    "pyproject.toml",
    "requirements.txt",
    "setup.py",
    "go.mod",
    "Cargo.toml",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
    "tsconfig.json",
    "vite.config.ts",
    "vite.config.js",
    "webpack.config.js",
    "next.config.js",
    "next.config.mjs",
    "next.config.ts",
    "docker-compose.yml",
    "docker-compose.yaml",
    "Makefile",
    "CMakeLists.txt",
    ".cursorrules",
    "AGENTS.md",
    "CLAUDE.md",
}

ENTRY_POINT_NAMES = {
    "main.ts",
    "main.tsx",
    "main.js",
    "main.jsx",
    "index.ts",
    "index.tsx",
    "index.js",
    "index.jsx",
    "app.ts",
    "app.tsx",
    "App.tsx",
    "App.jsx",
    "server.ts",
    "server.js",
    "manage.py",
    "main.go",
    "main.rs",
    "lib.rs",
}

LOW_PRIORITY_PARTS = {
    "test",
    "tests",
    "__tests__",
    "spec",
    "__mocks__",
    "mock",
    "mocks",
    "fixtures",
    "stories",
    "__snapshots__",
    "generated",
    "gen",
}

GLOBAL_CONFIG_PATH = Path.home() / ".cursor" / "context-cache" / "config.json"

PROJECT_TYPE_HINTS: dict[str, dict[str, Any]] = {
    "node_react": {
        "signals": ["package.json"],
        "deps": {"react", "react-dom"},
        "dirs": ["src", "app", "components", "pages", "hooks", "services", "lib"],
    },
    "node_next": {
        "signals": ["package.json", "next.config.js"],
        "deps": {"next"},
        "dirs": ["app", "pages", "src", "components", "lib", "api"],
    },
    "node_vue": {
        "signals": ["package.json"],
        "deps": {"vue"},
        "dirs": ["src", "components", "views", "composables", "stores"],
    },
    "node_generic": {
        "signals": ["package.json"],
        "deps": set(),
        "dirs": ["src", "lib", "app", "server", "api", "routes"],
    },
    "python": {
        "signals": ["pyproject.toml", "requirements.txt", "setup.py"],
        "deps": set(),
        "dirs": ["src", "app", "lib", "tests", "api", "services"],
    },
    "go": {
        "signals": ["go.mod"],
        "deps": set(),
        "dirs": ["cmd", "internal", "pkg", "api", "app"],
    },
    "rust": {
        "signals": ["Cargo.toml"],
        "deps": set(),
        "dirs": ["src", "crates", "benches", "examples"],
    },
    "java": {
        "signals": ["pom.xml", "build.gradle", "build.gradle.kts"],
        "deps": set(),
        "dirs": ["src", "app", "lib"],
    },
}


@dataclass
class CachePolicy:
    version: int = 2
    project_type: str = "unknown"
    inject_max_chars: int = 24000
    tree_max_depth: int = 4
    tree_max_entries: int = 400
    file_index_max_files: int = 1500
    excerpt_max_lines: int = 35
    excerpt_max_files: int = 18
    readme_max_lines: int = 80
    key_directories: list[str] = field(default_factory=list)
    entry_points: list[str] = field(default_factory=list)
    config_files: list[str] = field(default_factory=list)
    frameworks: list[str] = field(default_factory=list)
    source_file_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "generatedAt": datetime.now(timezone.utc).isoformat(),
            "projectType": self.project_type,
            "injectMaxChars": self.inject_max_chars,
            "treeMaxDepth": self.tree_max_depth,
            "treeMaxEntries": self.tree_max_entries,
            "fileIndexMaxFiles": self.file_index_max_files,
            "excerptMaxLines": self.excerpt_max_lines,
            "excerptMaxFiles": self.excerpt_max_files,
            "readmeMaxLines": self.readme_max_lines,
            "keyDirectories": self.key_directories,
            "entryPoints": self.entry_points,
            "configFiles": self.config_files,
            "frameworks": self.frameworks,
            "sourceFileCount": self.source_file_count,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CachePolicy:
        return cls(
            version=int(data.get("version", 2)),
            project_type=str(data.get("projectType", "unknown")),
            inject_max_chars=int(data.get("injectMaxChars", 24000)),
            tree_max_depth=int(data.get("treeMaxDepth", 4)),
            tree_max_entries=int(data.get("treeMaxEntries", 400)),
            file_index_max_files=int(data.get("fileIndexMaxFiles", 1500)),
            excerpt_max_lines=int(data.get("excerptMaxLines", 35)),
            excerpt_max_files=int(data.get("excerptMaxFiles", 18)),
            readme_max_lines=int(data.get("readmeMaxLines", 80)),
            key_directories=list(data.get("keyDirectories") or []),
            entry_points=list(data.get("entryPoints") or []),
            config_files=list(data.get("configFiles") or []),
            frameworks=list(data.get("frameworks") or []),
            source_file_count=int(data.get("sourceFileCount", 0)),
        )


def should_ignore(path: Path) -> bool:
    return any(part in IGNORE_DIRS for part in path.parts)


def load_global_config() -> dict[str, Any]:
    if not GLOBAL_CONFIG_PATH.is_file():
        return {}
    try:
        return json.loads(GLOBAL_CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def load_package_json(root: Path) -> dict[str, Any]:
    path = root / "package.json"
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def load_user_policy(cache_dir: Path) -> dict[str, Any] | None:
    path = cache_dir / "cache-policy.user.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def merge_policy(base: CachePolicy, overrides: dict[str, Any]) -> CachePolicy:
    mapping = {
        "injectMaxChars": "inject_max_chars",
        "treeMaxDepth": "tree_max_depth",
        "treeMaxEntries": "tree_max_entries",
        "fileIndexMaxFiles": "file_index_max_files",
        "excerptMaxLines": "excerpt_max_lines",
        "excerptMaxFiles": "excerpt_max_files",
        "readmeMaxLines": "readme_max_lines",
        "keyDirectories": "key_directories",
        "entryPoints": "entry_points",
    }
    for key, attr in mapping.items():
        if key in overrides:
            setattr(base, attr, overrides[key])
    return base


def detect_project_type(root: Path) -> tuple[str, list[str]]:
    package = load_package_json(root)
    all_deps: set[str] = set()
    for section in ("dependencies", "devDependencies", "peerDependencies"):
        deps = package.get(section) or {}
        if isinstance(deps, dict):
            all_deps.update(deps.keys())

    frameworks: list[str] = []
    for dep in sorted(all_deps):
        if dep in {"react", "react-dom", "next", "vue", "svelte", "angular", "express", "fastify"}:
            frameworks.append(dep)

    matched: list[tuple[int, str]] = []
    for project_type, hints in PROJECT_TYPE_HINTS.items():
        if project_type == "node_generic":
            continue
        signals = hints["signals"]
        if not all((root / signal).exists() for signal in signals[:1]):
            continue
        required_deps = hints["deps"]
        if required_deps and not required_deps.intersection(all_deps):
            if not any((root / signal).exists() for signal in signals[1:]):
                continue
        score = len(signals) + len(required_deps.intersection(all_deps)) * 2
        matched.append((score, project_type))

    if matched:
        matched.sort(reverse=True)
        return matched[0][1], frameworks

    for project_type, hints in PROJECT_TYPE_HINTS.items():
        if project_type.startswith("node"):
            continue
        if any((root / signal).exists() for signal in hints["signals"]):
            return project_type, frameworks

    if (root / "package.json").is_file():
        return "node_generic", frameworks

    return "unknown", frameworks


def count_source_files(root: Path, limit: int = 5000) -> int:
    count = 0
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if should_ignore(rel):
            continue
        if path.suffix.lower() not in SOURCE_EXTENSIONS:
            continue
        count += 1
        if count >= limit:
            break
    return count


def discover_key_directories(root: Path, project_type: str, source_count: int) -> list[str]:
    hints = PROJECT_TYPE_HINTS.get(project_type, PROJECT_TYPE_HINTS["node_generic"])
    candidate_names = list(hints["dirs"])

    for child in sorted(root.iterdir(), key=lambda item: item.name.lower()):
        if not child.is_dir() or child.name.startswith("."):
            continue
        if should_ignore(child.relative_to(root)):
            continue
        if child.name not in candidate_names:
            candidate_names.append(child.name)

    scored: list[tuple[int, str]] = []

    def score_directory(rel: str, local_count: int, hinted: bool) -> None:
        if local_count == 0:
            return
        depth_bonus = 12 if hinted else 0
        scored.append((local_count + depth_bonus, rel))

    for name in candidate_names:
        path = root / name
        if not path.is_dir():
            continue
        rel = name
        if should_ignore(Path(rel)):
            continue
        local_count = 0
        for file_path in path.rglob("*"):
            if not file_path.is_file():
                continue
            if should_ignore(file_path.relative_to(root)):
                continue
            if file_path.suffix.lower() in SOURCE_EXTENSIONS:
                local_count += 1
        hinted = name in hints["dirs"]
        score_directory(rel, local_count, hinted)

        if name in {"src", "app", "lib", "internal", "pkg"}:
            try:
                subdirs = sorted(path.iterdir(), key=lambda item: item.name.lower())
            except OSError:
                subdirs = []
            for subdir in subdirs:
                if not subdir.is_dir() or subdir.name.startswith("."):
                    continue
                sub_rel = f"{name}/{subdir.name}"
                if should_ignore(Path(sub_rel)):
                    continue
                sub_count = 0
                for file_path in subdir.rglob("*"):
                    if not file_path.is_file():
                        continue
                    if should_ignore(file_path.relative_to(root)):
                        continue
                    if file_path.suffix.lower() in SOURCE_EXTENSIONS:
                        sub_count += 1
                sub_hinted = subdir.name in hints["dirs"]
                score_directory(sub_rel, sub_count, sub_hinted)

    scored.sort(reverse=True)
    max_dirs = 10 if source_count > 300 else 12
    selected: list[str] = []
    for _, rel in scored:
        if rel in selected:
            continue
        if any(rel.startswith(f"{existing}/") or existing.startswith(f"{rel}/") for existing in selected):
            parent = rel.split("/")[0]
            if rel.count("/") == 0 and parent in selected:
                continue
        selected.append(rel)
        if len(selected) >= max_dirs:
            break
    return selected


def discover_entry_points(root: Path, key_dirs: list[str]) -> list[str]:
    found: list[str] = []
    search_roots = [root] + [root / d for d in key_dirs if (root / d).is_dir()]

    for search_root in search_roots:
        if not search_root.is_dir():
            continue
        try:
            children = list(search_root.iterdir())
        except OSError:
            continue
        for child in children:
            if child.is_file() and child.name in ENTRY_POINT_NAMES:
                found.append(child.relative_to(root).as_posix())
        if search_root == root:
            for name in ("src/main.tsx", "src/main.ts", "src/index.ts", "src/App.tsx", "cmd/main.go"):
                path = root / name
                if path.is_file():
                    found.append(name)

    unique: list[str] = []
    for item in found:
        if item not in unique:
            unique.append(item)
    return unique[:12]


def discover_config_files(root: Path) -> list[str]:
    found: list[str] = []
    for name in sorted(CONFIG_FILES):
        path = root / name
        if path.is_file():
            found.append(name)
    return found


def compute_dynamic_limits(source_count: int, global_config: dict[str, Any]) -> dict[str, int]:
    base_inject = int(global_config.get("cacheInjectChars", 24000))

    if source_count < 80:
        scale = 0.85
        tree_depth = 5
        tree_entries = 350
        index_max = 800
        excerpt_files = 12
    elif source_count < 300:
        scale = 1.0
        tree_depth = 4
        tree_entries = 400
        index_max = 1500
        excerpt_files = 18
    elif source_count < 800:
        scale = 1.15
        tree_depth = 4
        tree_entries = 500
        index_max = 2500
        excerpt_files = 22
    else:
        scale = 1.25
        tree_depth = 3
        tree_entries = 600
        index_max = 3500
        excerpt_files = 25

    inject_max = min(int(base_inject * scale), 48000)

    return {
        "inject_max_chars": inject_max,
        "tree_max_depth": tree_depth,
        "tree_max_entries": tree_entries,
        "file_index_max_files": index_max,
        "excerpt_max_files": excerpt_files,
    }


def analyze_project(root: Path, cache_dir: Path | None = None) -> CachePolicy:
    global_config = load_global_config()
    project_type, frameworks = detect_project_type(root)
    source_count = count_source_files(root)
    limits = compute_dynamic_limits(source_count, global_config)

    key_dirs = discover_key_directories(root, project_type, source_count)
    entry_points = discover_entry_points(root, key_dirs)
    config_files = discover_config_files(root)

    policy = CachePolicy(
        project_type=project_type,
        inject_max_chars=limits["inject_max_chars"],
        tree_max_depth=limits["tree_max_depth"],
        tree_max_entries=limits["tree_max_entries"],
        file_index_max_files=limits["file_index_max_files"],
        excerpt_max_files=limits["excerpt_max_files"],
        key_directories=key_dirs,
        entry_points=entry_points,
        config_files=config_files,
        frameworks=frameworks,
        source_file_count=source_count,
    )

    if cache_dir is not None:
        user_policy = load_user_policy(cache_dir)
        if user_policy:
            policy = merge_policy(policy, user_policy)

    return policy


def score_file(path: Path, root: Path, policy: CachePolicy) -> int:
    rel = path.relative_to(root).as_posix()
    rel_path = Path(rel)
    score = 0

    if rel in policy.entry_points:
        score += 120
    if path.name in CONFIG_FILES:
        score += 100
    if rel in policy.config_files:
        score += 90

    for index, key_dir in enumerate(policy.key_directories):
        if rel == key_dir or rel.startswith(f"{key_dir}/"):
            score += 70 - index * 3
            break

    depth = len(rel_path.parts)
    if depth <= 2:
        score += 25
    elif depth <= 4:
        score += 10
    elif depth >= 7:
        score -= 15

    lower_parts = {part.lower() for part in rel_path.parts}
    if lower_parts.intersection(LOW_PRIORITY_PARTS):
        score -= 40
    if any(part.endswith((".test.", ".spec.")) for part in rel_path.parts):
        score -= 35
    if path.suffix.lower() in {".md", ".json", ".yaml", ".yml"}:
        score += 5

    try:
        size = path.stat().st_size
        if size > 120_000:
            score -= 20
        elif size < 8000:
            score += 8
    except OSError:
        pass

    return score


def rank_source_files(root: Path, policy: CachePolicy) -> list[tuple[int, Path]]:
    ranked: list[tuple[int, Path]] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if should_ignore(rel):
            continue
        if path.suffix.lower() not in SOURCE_EXTENSIONS:
            continue
        if path.name in {"package-lock.json", "yarn.lock", "pnpm-lock.yaml"}:
            continue
        ranked.append((score_file(path, root, policy), path))

    ranked.sort(key=lambda item: (-item[0], item[1].as_posix()))
    return ranked
