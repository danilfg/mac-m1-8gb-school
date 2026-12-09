#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
PY=/opt/homebrew/opt/python@3.12/bin/python3.12
[[ -x "$PY" ]] || { echo 'Python unavailable; run the installer to repair dependencies.'; exit 1; }
WORK=$(mktemp -d)
chmod 700 "$WORK"
trap 'rm -rf "$WORK"' EXIT
export HOMEBREW_NO_ASK=1 NONINTERACTIVE=1
ARCHIVE=$("$PY" release_update.py macos "$WORK" 0.8.12)
if [[ -z "$ARCHIVE" ]]; then
 /usr/bin/open -n -a '/Applications/ИИ-репетитор.app' --args --setup --automatic-update
 exit 0
fi
"$PY" - "$ARCHIVE" <<'PYTHON'
import sys, zipfile
from pathlib import PurePosixPath
with zipfile.ZipFile(sys.argv[1]) as archive:
    for name in archive.namelist():
        path = PurePosixPath(name)
        if path.is_absolute() or ".." in path.parts:
            raise SystemExit("Unsafe release archive")
PYTHON
/usr/bin/ditto -x -k "$ARCHIVE" "$WORK"
APP="$WORK/StudyTutor.app"
/usr/bin/codesign --verify --deep --strict "$APP"
/usr/bin/open -W -n "$APP" --args --setup --automatic-update
