---
name: connect-dashboard-usage
description: One-click connect to your Cursor dashboard usage data (no cookie copy/paste)
---

# Connect Dashboard Usage

Connect this plugin to your personal Cursor dashboard in one step.

## One click

Run this command in Agent chat:

```text
/connect-dashboard-usage
```

Or from terminal:

```bash
PLUGIN_ROOT="$(python3 -c 'import json, pathlib; p=pathlib.Path.home()/".cursor/context-cache/config.json"; print(json.loads(p.read_text()).get("pluginRoot","") if p.is_file() else "")')"
"${PLUGIN_ROOT}/scripts/connect-dashboard.sh"
```

## What happens

The plugin reads your existing Cursor IDE login from the local session database and connects automatically. No browser DevTools, no cookie copy/paste.

Requirements:

- You are logged in to Cursor IDE with the account you want to track
- Cursor has written `cursorAuth/accessToken` to local state storage

## Automatic connect

The plugin also tries to connect automatically when you open a workspace. If you are logged in to Cursor, setup is usually zero-click.

## Fallback

If automatic connect fails (for example on a remote machine without your local Cursor login), the command falls back to manual browser token setup.

## Verify

```bash
PLUGIN_ROOT="$(python3 -c 'import json, pathlib; p=pathlib.Path.home()/".cursor/context-cache/config.json"; print(json.loads(p.read_text()).get("pluginRoot","") if p.is_file() else "")')"
python3 "${PLUGIN_ROOT}/scripts/dashboard_usage.py"
```
