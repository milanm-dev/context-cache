---
name: context-cache
description: >-
  Uses pre-built project context cache to reduce token usage and tracks Cursor
  dashboard usage per user. Prefer cached architecture summaries over full
  codebase exploration. Use when starting work in a repository with
  .cursor/context-cache/, when the user mentions context-cache plugin, token
  savings, cached context, or usage cost tracking.
disable-model-invocation: true
---

# Context Cache

## Quick start

1. Check `.cursor/context-cache/summary.md` for architecture, tree, and conventions.
2. Use `.cursor/context-cache/file-index.json` to locate files without scanning the repo.
3. Read source files only when the task needs line-level details.

## Token-saving rules

- Do not run broad exploratory searches if the cache already answers the question.
- Prefer targeted `Read`/`Grep` on specific paths from the file index.
- Avoid re-reading `README.md`, `package.json`, or rules if they are in the cache.

## Dashboard usage

- Dashboard session auto-connects from the local Cursor IDE login.
- Usage appears in the terminal monitor and optional notifications after each Agent prompt.
- Numbers match `cursor.com/dashboard/usage` for the authenticated user.

## Refresh cache

Run the `refresh-context-cache` command after major refactors or new top-level modules.
