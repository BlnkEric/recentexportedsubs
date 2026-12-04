#!/usr/bin/env bash
# Publish the freshly built subscriptions to GitHub (the "CI/CD" half).
#
#   ./deploy_export.sh            sync subs/ -> ~/recentexportedsubs -> push
#   ./deploy_export.sh "msg"      custom commit message
#
# Authentication uses Git's existing SSH configuration. This script does not
# create credentials or change GitHub settings.
set -euo pipefail

SRC="$(cd "$(dirname "$0")" && pwd)"
DST="${V2SYNC_PUBLISH_DIR:-$HOME/recentexportedsubs}"
REMOTE="git@github.com:BlnkEric/recentexportedsubs.git"
MSG="${1:-export $(date -u +%Y-%m-%dT%H:%M:%SZ)}"

[ -f "$SRC/subs/index.json" ] || { echo "no subs/index.json; run ./run_sync.py sync first"; exit 1; }

if [ ! -e "$DST" ]; then
  mkdir -p "$(dirname "$DST")"
  git clone --branch main "$REMOTE" "$DST"
fi

if ! git -C "$DST" rev-parse --git-dir >/dev/null 2>&1; then
  echo "publisher path is not a valid Git checkout: $DST" >&2
  echo "Move it aside after reviewing its contents, then rerun this script to clone the remote." >&2
  exit 1
fi

if ! origin=$(git -C "$DST" remote get-url origin 2>/dev/null); then
  echo "publisher checkout has no origin remote: $DST" >&2
  exit 1
fi

case "$origin" in
  "$REMOTE"|"https://github.com/BlnkEric/recentexportedsubs.git"|"https://github.com/BlnkEric/recentexportedsubs")
    ;;
  *)
    echo "publisher origin does not match $REMOTE: $origin" >&2
    exit 1
    ;;
esac

git -C "$DST" pull --ff-only origin main

mapfile -t FILES < <(python3 - "$SRC/subs/index.json" <<'PY'
import json
import pathlib
import sys

index = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
groups = index.get("groups")
if not isinstance(groups, dict) or not groups:
    raise SystemExit("subscription index has no groups")

for metadata in groups.values():
    name = metadata.get("file") if isinstance(metadata, dict) else None
    if not isinstance(name, str) or pathlib.PurePath(name).name != name or not name.endswith(".txt"):
        raise SystemExit(f"invalid subscription filename in index: {name!r}")
    print(name)
PY
)

for file in "${FILES[@]}"; do
  [ -f "$SRC/subs/$file" ] || { echo "missing indexed subscription: $SRC/subs/$file" >&2; exit 1; }
  cp "$SRC/subs/$file" "$DST/$file"
done
cp "$SRC/subs/index.json" "$DST/index.json"

git -C "$DST" add -- "${FILES[@]}" index.json
if git -C "$DST" diff --cached --quiet; then
  echo "nothing changed — subscriptions are already up to date"
  exit 0
fi

git -C "$DST" commit -m "$MSG"
git -C "$DST" push origin HEAD:main

COUNT=$(python3 -c 'import json,sys;d=json.load(open(sys.argv[1], encoding="utf-8"));print(sum(m["count"] for m in d["groups"].values()))' "$DST/index.json")
echo "pushed $COUNT configs"
echo "  https://raw.githubusercontent.com/BlnkEric/recentexportedsubs/main/Export.txt"
