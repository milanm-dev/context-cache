# Context Cache

Cursor plugin that **caches project context** to reduce token usage and shows **per-user dashboard usage** (tokens and estimated cost) after each Agent prompt.

Zero configuration: install, enable, open a trusted workspace.

## Features

- **Context cache** — builds a project summary once, injects it on every Agent session
- **Incremental updates** — refreshes file index after edits
- **Auto dashboard connect** — reads your Cursor IDE login (no cookie copy/paste)
- **Usage monitor terminal** — dedicated tab via `runOn: folderOpen` task
- **Notifications** — toast or optional alert after each Agent prompt
- **CLI status line** — input/output tokens and cost in Cursor CLI
- **Project hooks** — installs reliable `.cursor/hooks.json` wrappers in the workspace

## Install

### Cursor Marketplace (recommended)

1. Open **Customize** in the Cursor sidebar
2. Search for **context-cache**
3. Click **Install** and **Enable**

### Local install (development)

```bash
git clone https://github.com/milanm-dev/context-cache.git \
  ~/.cursor/plugins/local/context-cache
```

Restart Cursor or run **Developer: Reload Window**.

## Quick start

1. Install and enable the plugin
2. Open a **trusted** workspace
3. Use Agent chat normally

The plugin will:

- build `.cursor/context-cache/` in your project
- connect to your Cursor dashboard session automatically
- open a usage monitor terminal tab
- show usage after each Agent prompt

## Commands

| Command | Description |
|---------|-------------|
| `/connect-dashboard-usage` | Force reconnect dashboard session |
| `/refresh-context-cache` | Rebuild project context cache |
| `/start-usage-terminal` | Manually watch usage log in terminal |
| `/enable-auto-usage-terminal` | Reinstall auto terminal task |

## Configuration

Global config: `~/.cursor/context-cache/config.json`

```json
{
  "notifyOnUsage": true,
  "notifyStyle": "banner",
  "notifyDurationSeconds": 12,
  "autoTerminal": true
}
```

| Key | Default | Description |
|-----|---------|-------------|
| `notifyOnUsage` | `true` | Show usage notification after each prompt |
| `notifyStyle` | `banner` | `banner` (toast) or `alert` (macOS dialog) |
| `notifyDurationSeconds` | `12` | Alert duration (3–60), macOS only |
| `autoTerminal` | `true` | Install usage monitor terminal task |
| `cacheInjectChars` | `24000` | Base inject budget; scaled per project size |

### Estimated cache savings (tokens & cost)

The plugin estimates how many **input tokens** and **USD** you save by using cached context instead of broad repo exploration. Savings are shown in:

- usage monitor terminal (`tail -f ~/.cursor/context-cache/terminal-usage.log`)
- macOS/Linux notifications after each Agent prompt
- CLI status line (when dashboard is connected)

Tracked in `~/.cursor/context-cache/savings.json` (global, per user).

> Savings are **heuristic estimates**, not exact Cursor billing numbers. They compare likely file-exploration cost vs. one-time cache injection per session.

### Per-project dynamic cache (automatic)

On every workspace open (or manual refresh), the plugin:

1. Detects project type (React, Next.js, Python, Go, Rust, Java, …)
2. Discovers key directories and entry points from the actual repo layout
3. Scores source files by importance (config, entry points, core modules)
4. Scales cache limits by project size (tree depth, file index, excerpts, inject size)
5. Writes auto-generated policy to `.cursor/context-cache/cache-policy.json`

Optional overrides (per project): create `.cursor/context-cache/cache-policy.user.json`

```json
{
  "injectMaxChars": 32000,
  "excerptMaxFiles": 25,
  "keyDirectories": ["src/api", "internal/handlers"]
}
```

## Project files (auto-generated)

```text
.cursor/context-cache/
  summary.md           # injected context
  architecture.md      # detected structure
  cache-policy.json    # auto policy for this repo
  file-index.json      # prioritized file list
  manifest.json
.cursor/hooks.json         # project hook wrappers
.cursor/hooks/             # hook launcher scripts
.vscode/tasks.json         # usage monitor task (if not present)
```

Add to your project `.gitignore`:

```gitignore
.cursor/context-cache/
.cursor/hooks.json
.cursor/hooks/
```

## Requirements

- Cursor with plugins and hooks support
- Python 3 (pre-installed on macOS)
- Logged in to Cursor IDE (for dashboard auto-connect)
- Trusted workspace (required for hooks and automatic tasks)

## Privacy and security

- Reads `cursorAuth/accessToken` from your local Cursor state database
- Stores session data only in `~/.cursor/context-cache/config.json` (chmod 600)
- Uses unofficial dashboard endpoints also used by `cursor.com/dashboard/usage`
- Does not send data to third-party servers

## Limitations

- Dashboard API is unofficial and may change
- IDE chat does not show per-message cost inline (terminal + notifications only)
- Toast notification duration is controlled by macOS
- Untrusted workspaces disable hooks and automatic tasks

## Uninstall

1. Disable the plugin in **Customize**
2. Remove local install:

```bash
rm -rf ~/.cursor/plugins/local/context-cache
```

3. Optional cleanup:

```bash
rm -rf ~/.cursor/context-cache
```

4. Remove auto terminal task:

```bash
~/.cursor/plugins/local/context-cache/scripts/setup-auto-terminal.sh --uninstall
```

## Development

```bash
git clone https://github.com/milanm-dev/context-cache.git
ln -sf "$(pwd)/cursor-context-cache-plugin" ~/.cursor/plugins/local/context-cache
```

Test dashboard connect:

```bash
python3 scripts/dashboard_usage.py
```

Test usage log line:

```bash
echo '{"status":"completed","model_id":"composer-2.5"}' | scripts/log-usage-on-stop.sh
```

## Publish

See [PUBLISHING.md](PUBLISHING.md).

## License

MIT — see [LICENSE](LICENSE).
