---
name: enable-auto-usage-terminal
description: Auto-open a dedicated terminal tab with live Agent usage when the workspace opens
---

# Enable Auto Usage Terminal

Automatically open a dedicated terminal tab that watches dashboard usage after each Agent prompt.

## One-time per workspace

Run in Agent chat:

```text
/enable-auto-usage-terminal
```

Or terminal:

```bash
PLUGIN_ROOT="$(python3 -c 'import json, pathlib; p=pathlib.Path.home()/".cursor/context-cache/config.json"; print(json.loads(p.read_text()).get("pluginRoot","") if p.is_file() else "")')"
"${PLUGIN_ROOT}/scripts/setup-auto-terminal.sh"
```

## What it does

1. Adds a `runOn: folderOpen` task to `.vscode/tasks.json`
2. Sets `task.allowAutomaticTasks: on` in `.vscode/settings.json`
3. Opens the usage monitor terminal whenever you open this workspace

## First launch

After setup, run **Developer: Reload Window** or reopen the folder.

If Cursor asks about automatic tasks, choose **Allow Automatic Tasks in Folder**.

## Disable

```bash
PLUGIN_ROOT="$(python3 -c 'import json, pathlib; p=pathlib.Path.home()/".cursor/context-cache/config.json"; print(json.loads(p.read_text()).get("pluginRoot","") if p.is_file() else "")')"
"${PLUGIN_ROOT}/scripts/setup-auto-terminal.sh" --uninstall
```
