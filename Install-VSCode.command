#!/bin/bash
set -euo pipefail
if [[ $EUID -eq 0 ]]; then echo 'Запусти под нужным пользователем, без sudo.'; exit 1; fi
BASE='/Library/Application Support/StudyTutor/vscode'
DEST="$HOME/.vscode/extensions/local.studytutor-0.2.0"
mkdir -p "$DEST"
cp "$BASE/package.json" "$BASE/extension.js" "$DEST/"
echo 'Расширение установлено в текущий профиль. Полностью перезапусти VS Code.'
/usr/bin/open -a 'Visual Studio Code'
