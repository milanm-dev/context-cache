#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "${SCRIPT_DIR}/lib/common.sh"

payload="$(read_hook_input)"
workspace_root="$(get_workspace_root "${payload}")"
file_path="$(python3 -c 'import json,sys; print(json.load(sys.stdin).get("file_path",""))' <<<"${payload}")"

if [[ -z "${file_path}" ]]; then
  exit 0
fi

cache_dir="$(get_cache_dir "${workspace_root}")"
manifest_path="${cache_dir}/manifest.json"
file_index_path="${cache_dir}/file-index.json"

python3 - "${manifest_path}" "${file_index_path}" "${file_path}" <<'PY'
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

manifest_path = Path(sys.argv[1])
file_index_path = Path(sys.argv[2])
edited_path = Path(sys.argv[3])

if manifest_path.is_file():
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
else:
    manifest = {}

manifest["lastEditedFile"] = str(edited_path)
manifest["lastEditedAt"] = datetime.now(timezone.utc).isoformat()
manifest_path.parent.mkdir(parents=True, exist_ok=True)
manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

if not file_index_path.is_file():
    sys.exit(0)

workspace_root = Path(manifest.get("workspaceRoot") or edited_path.anchor)
for parent in [edited_path.parent, *edited_path.parents]:
    if (parent / ".git").exists() or (parent / "package.json").exists():
        workspace_root = parent
        break

try:
    rel = edited_path.resolve().relative_to(workspace_root.resolve()).as_posix()
except ValueError:
    rel = edited_path.name

data = json.loads(file_index_path.read_text(encoding="utf-8"))
files = data.get("files") or []
updated = False
for entry in files:
    if entry.get("path") == rel:
        try:
            stat = edited_path.stat()
        except OSError:
            break
        entry["modifiedAt"] = datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat()
        entry["size"] = stat.st_size
        updated = True
        break

if not updated:
    try:
        stat = edited_path.stat()
    except OSError:
        sys.exit(0)
    files.append(
        {
            "path": rel,
            "size": stat.st_size,
            "modifiedAt": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
        }
    )
    files.sort(key=lambda item: item["path"])

data["files"] = files
data["fileCount"] = len(files)
data["generatedAt"] = datetime.now(timezone.utc).isoformat()
file_index_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
PY

exit 0
