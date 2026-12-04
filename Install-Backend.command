#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
BASE='/Library/Application Support/StudyTutor'
PLIST='/Library/LaunchDaemons/tech.studytutor.local.plist'
LABEL='tech.studytutor.local'
SVC='_studytutor'
if [[ $(uname -s) != Darwin || $(uname -m) != arm64 || $EUID -eq 0 ]]; then echo 'Запусти в нативном Terminal на Apple Silicon из аккаунта администратора, без sudo.'; exit 1; fi
sudo -v
if [[ ! -x /opt/homebrew/bin/brew ]]; then
 echo 'Homebrew может запросить установку Command Line Tools.'
 /bin/bash -c "$(/usr/bin/curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
fi
BREW=/opt/homebrew/bin/brew
"$BREW" install llama.cpp python poppler tesseract tesseract-lang
for app in ${TUTOR_APPS-thonny visual-studio-code}; do
 "$BREW" install --cask "$app" || echo "Не удалось установить $app; установи вручную."
done
LLAMA=/opt/homebrew/bin/llama-cli
PYTHON=/opt/homebrew/bin/python3
[[ -x "$LLAMA" && -x "$PYTHON" ]] || { echo 'Не найдены llama-cli или python3.'; exit 1; }
"$PYTHON" -B -c 'import ast; ast.parse(open("tutor.py").read()); ast.parse(open("gateway.py").read())'
/opt/homebrew/bin/tesseract --list-langs | grep -qx rus
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
download() {
 local name="$1" url="$2" minimum="$3"
 if sudo test -s "$BASE/private/$name"; then return; fi
 echo "Скачивание $name"
 if [[ -n "${TUTOR_PROGRESS_DIR:-}" ]]; then
  printf '%s\t%s\n' "$name" "$TMP/$name" > "$TUTOR_PROGRESS_DIR/download"
  if ! /usr/bin/curl --progress-bar --fail --location --retry 3 --proto '=https' --proto-redir '=https' -o "$TMP/$name" "$url" 2>"$TUTOR_PROGRESS_DIR/download.log"; then
   cat "$TUTOR_PROGRESS_DIR/download.log" >&2
   rm -f "$TUTOR_PROGRESS_DIR/download"
   return 1
  fi
  rm -f "$TUTOR_PROGRESS_DIR/download"
 else
  /usr/bin/curl --progress-bar --fail --location --retry 3 --proto '=https' --proto-redir '=https' -o "$TMP/$name" "$url"
 fi
 [[ $(/usr/bin/stat -f %z "$TMP/$name") -gt "$minimum" && $(/usr/bin/head -c 4 "$TMP/$name") == GGUF ]]
}
PROFILE="${TUTOR_PROFILE:-4B}"
case "$PROFILE" in 2B) MODEL_MIN=1000000000;; 4B) MODEL_MIN=2500000000;; *) echo 'Неизвестный профиль'; exit 1;; esac
download "qwen-$PROFILE.gguf" "https://huggingface.co/unsloth/Qwen3.5-$PROFILE-GGUF/resolve/main/Qwen3.5-$PROFILE-Q4_K_M.gguf" "$MODEL_MIN"
download guard.gguf 'https://huggingface.co/QuantFactory/Qwen3Guard-Gen-0.6B-GGUF/resolve/main/Qwen3Guard-Gen-0.6B.Q4_K_M.gguf' 400000000
sudo -v
sudo launchctl bootout "system/$LABEL" 2>/dev/null || true
if ! /usr/bin/id "$SVC" >/dev/null 2>&1; then
 USED=$(/usr/bin/dscl . -list /Users UniqueID | /usr/bin/awk '{print $NF}')
 UID_NEW=''
 for i in $(/usr/bin/seq 450 499); do if ! /usr/bin/grep -qx "$i" <<<"$USED"; then UID_NEW=$i; break; fi; done
 [[ -n "$UID_NEW" ]] || { echo 'Не найден свободный системный UID.'; exit 1; }
 sudo /usr/bin/dscl . -create /Users/$SVC
 sudo /usr/bin/dscl . -create /Users/$SVC UniqueID "$UID_NEW"
 sudo /usr/bin/dscl . -create /Users/$SVC PrimaryGroupID 20
 sudo /usr/bin/dscl . -create /Users/$SVC RealName 'StudyTutor Service'
 sudo /usr/bin/dscl . -create /Users/$SVC UserShell /usr/bin/false
 sudo /usr/bin/dscl . -create /Users/$SVC NFSHomeDirectory "$BASE/private"
 sudo /usr/bin/dscl . -create /Users/$SVC IsHidden 1
 sudo /usr/bin/dscl . -create /Users/$SVC Password '*'
fi
sudo /usr/bin/install -d -o root -g wheel -m 755 "$BASE"
sudo /usr/bin/install -d -o "$SVC" -g staff -m 700 "$BASE/private"
sudo /usr/bin/install -o root -g wheel -m 644 tutor.py "$BASE/tutor.py"
sudo /usr/bin/install -o root -g wheel -m 644 index.html "$BASE/index.html"
sudo /usr/bin/install -d -o root -g wheel -m 755 "$BASE/vscode"
sudo /usr/bin/install -o root -g wheel -m 644 vscode/package.json "$BASE/vscode/package.json"
sudo /usr/bin/install -o root -g wheel -m 644 vscode/extension.js "$BASE/vscode/extension.js"
sudo /usr/bin/install -o root -g wheel -m 755 Install-VSCode.command "$BASE/Install-VSCode.command"
for name in "qwen-$PROFILE.gguf" guard.gguf; do
 if [[ -f "$TMP/$name" ]]; then sudo /usr/bin/install -o "$SVC" -g staff -m 400 "$TMP/$name" "$BASE/private/$name"; fi
 sudo /usr/sbin/chown "$SVC":staff "$BASE/private/$name"
 sudo /bin/chmod 400 "$BASE/private/$name"
done
sudo /bin/ln -sfn "qwen-$PROFILE.gguf" "$BASE/private/model.gguf"
ENTRY=tutor.py
if [[ "${TUTOR_EDITION:-legacy}" == openwebui ]]; then
 sudo /usr/bin/install -o root -g wheel -m 644 gateway.py "$BASE/gateway.py"
 ENTRY=gateway.py
fi
cat > "$TMP/service.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>$LABEL</string>
<key>ProgramArguments</key><array><string>$PYTHON</string><string>-B</string><string>$BASE/$ENTRY</string></array>
<key>UserName</key><string>$SVC</string>
<key>WorkingDirectory</key><string>$BASE</string>
<key>EnvironmentVariables</key><dict><key>HOME</key><string>$BASE/private</string><key>TUTOR_GPU</key><string>99</string><key>TUTOR_LANG</key><string>${TUTOR_LANG:-ru}</string></dict>
<key>RunAtLoad</key><true/><key>KeepAlive</key><true/><key>ThrottleInterval</key><integer>15</integer>
<key>StandardOutPath</key><string>/dev/null</string><key>StandardErrorPath</key><string>/dev/null</string>
</dict></plist>
EOF
/usr/bin/plutil -lint "$TMP/service.plist"
sudo /usr/bin/install -o root -g wheel -m 644 "$TMP/service.plist" "$PLIST"
sudo launchctl enable "system/$LABEL"
sudo launchctl bootstrap system "$PLIST"
URL=http://127.0.0.1:8765/
if [[ "${TUTOR_EDITION:-legacy}" == openwebui ]]; then URL=http://127.0.0.1:8080/; fi
/usr/bin/osacompile -o "$TMP/ИИ-репетитор.app" -e "do shell script \"/usr/bin/open -a Safari $URL\""
if [[ -n "${TUTOR_APP_BUNDLE:-}" && -d "$TUTOR_APP_BUNDLE/Contents/MacOS" ]]; then
 if [[ "$TUTOR_APP_BUNDLE" != '/Applications/ИИ-репетитор.app' ]]; then
  sudo /usr/bin/ditto "$TUTOR_APP_BUNDLE" '/Applications/ИИ-репетитор.app'
 fi
else
 sudo /usr/bin/ditto "$TMP/ИИ-репетитор.app" '/Applications/ИИ-репетитор.app'
fi
sudo /usr/sbin/chown -R root:wheel '/Applications/ИИ-репетитор.app'
sudo /bin/chmod -R go-w '/Applications/ИИ-репетитор.app'
for i in {1..15}; do
 if /usr/bin/curl -fsS --max-time 2 http://127.0.0.1:8765/health; then
  echo; echo 'Служба доступна. Проверь генерацию и модерацию по README до использования ребёнком.'
  if [[ "${TUTOR_EDITION:-legacy}" != openwebui ]]; then /usr/bin/open -a Safari "$URL"; fi
  exit 0
 fi
 sleep 1
done
echo 'Служба не отвечает. Проверь sudo launchctl print system/tech.studytutor.local'
exit 1
