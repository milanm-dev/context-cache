---
name: configure-dashboard-token
description: Connect the context-cache plugin to your personal Cursor dashboard usage data
---

# Configure Dashboard Token

Connect this plugin to your personal Cursor dashboard so the CLI shows **exact** token and cost data for your account (same source as `cursor.com/dashboard/usage`).

## One-time setup per user

1. Open https://cursor.com/dashboard/usage while logged in
2. Open browser DevTools
3. Go to **Application → Cookies → https://cursor.com**
4. Copy `WorkosCursorSessionToken`
5. Run:

```bash
PLUGIN_ROOT="$(python3 -c 'import json, pathlib; p=pathlib.Path.home()/".cursor/context-cache/config.json"; print(json.loads(p.read_text()).get("pluginRoot","") if p.is_file() else "")')"
"${PLUGIN_ROOT}/scripts/configure-dashboard-token.sh"
```

Or non-interactive:

```bash
PLUGIN_ROOT="$(python3 -c 'import json, pathlib; p=pathlib.Path.home()/".cursor/context-cache/config.json"; print(json.loads(p.read_text()).get("pluginRoot","") if p.is_file() else "")')"
"${PLUGIN_ROOT}/scripts/configure-dashboard-token.sh" --token 'YOUR_TOKEN'
```

## Verify

```bash
PLUGIN_ROOT="$(python3 -c 'import json, pathlib; p=pathlib.Path.home()/".cursor/context-cache/config.json"; print(json.loads(p.read_text()).get("pluginRoot","") if p.is_file() else "")')"
python3 "${PLUGIN_ROOT}/scripts/dashboard_usage.py"
```

Expected output:

```text
Dashboard usage for you@company.com
Last request: claude-4.6-sonnet ... | in 12.4K | out 2.1K | $0.0600
Today: 14 events | in 180.2K | out 42.1K | $1.2400
```

## Where data is stored

```text
~/.cursor/context-cache/config.json     # your session token (chmod 600)
~/.cursor/context-cache/usage-cache.json
```

## Notes

- Token expires periodically; re-run setup when dashboard calls start failing
- Uses unofficial dashboard endpoints (same approach as community usage tools)
- Data is fetched per user from your own Cursor session, not shared across teammates
