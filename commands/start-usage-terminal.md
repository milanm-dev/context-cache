---
name: start-usage-terminal
description: Open a terminal view that auto-updates with token usage after each Agent prompt
---

# Start Usage Terminal

Show live dashboard usage in a terminal while you use Agent chat.

## Steps

1. Open a terminal tab in Cursor
2. Run:

```bash
PLUGIN_ROOT="$(python3 -c 'import json, pathlib; p=pathlib.Path.home()/".cursor/context-cache/config.json"; print(json.loads(p.read_text()).get("pluginRoot","") if p.is_file() else "")')"
"${PLUGIN_ROOT}/scripts/start-usage-terminal.sh"
```

3. Leave that terminal open
4. Use Agent chat normally — after each prompt finishes, a new usage line appears automatically

## Example output

```text
[09:52:11] completed | composer-2.5 | in 985 | out 621 | last $0.0000 | today 7 req $0.00
[09:54:03] completed | claude-sonnet-4 | in 12.4K | out 2.1K | last $0.0600 | today 8 req $0.06
```

## Log file

```text
~/.cursor/context-cache/terminal-usage.log
```

Data comes from your personal Cursor dashboard session.
