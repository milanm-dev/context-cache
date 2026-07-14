---
name: refresh-context-cache
description: Rebuild the project context cache to refresh architecture summary and file index
---

# Refresh Context Cache

Rebuild the cached project context used by the `context-cache` plugin.

## Steps

1. Run the cache builder from the workspace root:

```bash
PLUGIN_ROOT="$(python3 -c 'import json, pathlib; p=pathlib.Path.home()/".cursor/context-cache/config.json"; print(json.loads(p.read_text()).get("pluginRoot","") if p.is_file() else "")')"
python3 "${PLUGIN_ROOT}/scripts/build_context_cache.py" "$(pwd)"
```

2. Confirm these files were updated:

- `.cursor/context-cache/summary.md`
- `.cursor/context-cache/file-index.json`
- `.cursor/context-cache/manifest.json`

3. Start a new Composer session or tab so `sessionStart` injects the refreshed cache.

## When to refresh

- After large refactors or new top-level modules
- When the cache is older than one hour
- When architecture in chat does not match the current codebase
