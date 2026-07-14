# Publishing to Cursor Marketplace

## Pre-submission checklist

- [x] Valid `.cursor-plugin/plugin.json` manifest (v1.8.0+)
- [x] Unique name: `context-cache`
- [x] Clear description and keywords
- [x] Rules, skills, and commands with YAML frontmatter
- [x] Logo at `assets/logo.png` (+ `assets/logo.svg` source)
- [x] README with install and usage instructions
- [x] MIT `LICENSE`
- [x] Relative hook paths in `hooks/hooks.json` (no `..` or absolute paths)
- [x] Dynamic plugin root resolution (works for local + marketplace install)
- [x] Tested locally via `~/.cursor/plugins/local/context-cache`

## 1. Create public GitHub repository

The plugin repo is currently **not** a git repository. Run:

```bash
cd /Users/m.milenkovic/work/cursor-context-cache-plugin

git init
git add .
git commit -m "feat: initial context-cache marketplace release v1.8.0"
git branch -M main
```

Create a **public** repo on GitHub, then:

```bash
git remote add origin https://github.com/milanm-dev/context-cache.git
git push -u origin main
git tag v1.8.0
git push origin v1.8.0
```

### Verify URLs in manifest

Update if your GitHub username differs from `milenkovic`:

- `.cursor-plugin/plugin.json` → `homepage`, `repository`

## 2. Submit to Cursor Marketplace

1. Open [cursor.com/marketplace/publish](https://cursor.com/marketplace/publish)
2. Submit the **public** repository URL, e.g.  
   `https://github.com/milanm-dev/context-cache`
3. Wait for manual review by the Cursor team

Requirements:

- Repository must be **public** (open source)
- Plugin must pass security/review guidelines
- Review can take several days

## 3. After approval

Users install from:

**Customize → Plugins → Search "context-cache" → Install → Enable**

No manual clone required. Plugin hooks run from the marketplace install path; `pluginRoot` is saved to `~/.cursor/context-cache/config.json` on first workspace open.

## 4. Version bumps (after initial release)

1. Bump `version` in `.cursor-plugin/plugin.json`
2. Commit and tag:

```bash
git commit -am "chore: release v1.8.1"
git tag v1.8.1
git push origin main --tags
```

3. Marketplace may sync automatically or require re-review (per Cursor process)

## What reviewers should know

This plugin:

- Uses Cursor hooks: `workspaceOpen`, `sessionStart`, `afterFileEdit`, `stop`
- Installs project-level `.cursor/hooks.json` wrappers for reliable Agent chat integration
- Auto-detects session token from local Cursor SQLite state (`cursorAuth/accessToken`)
- Calls unofficial dashboard endpoints from `cursor.com/dashboard/usage`
- Writes auto-generated files under `.cursor/context-cache/` and optionally `.vscode/tasks.json`
- Shows **estimated** cache savings (tokens/USD) — heuristic, not official billing

Network calls: only to `cursor.com` using the user's own session. No third-party telemetry.

## Local dev vs marketplace

| Install | Path |
|---------|------|
| Local dev | `~/.cursor/plugins/local/context-cache` |
| Marketplace | Cursor-managed cache under `~/.cursor/plugins/cache/...` |

Both use dynamic `pluginRoot` resolution — no hardcoded install path in runtime code.

## Logo not showing locally?

Cursor loads plugin logos from **GitHub raw URLs** (`raw.githubusercontent.com/...`), not from your local folder.

Until the repo is **public on GitHub** and pushed, the logo in **Customize → Plugins** may appear blank.

After `git push`, run **Developer: Reload Window**.

Preview the logo locally:

```bash
open assets/logo.png
```

## Optional: remove local install after marketplace approval

Once the marketplace version is installed:

```bash
rm -rf ~/.cursor/plugins/local/context-cache
```

Then **Developer: Reload Window**.
