#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
BASE='/Library/Application Support/StudyTutor'
PLIST='/Library/LaunchDaemons/tech.studytutor.local.plist'
LABEL='tech.studytutor.local'
SVC='_studytutor'
source ./Install-Preflight.command
if [[ $(uname -s) != Darwin || $(uname -m) != arm64 || ( $EUID -eq 0 && "${TUTOR_GUI_AUTHORIZED:-0}" != 1 ) ]]; then echo 'Запусти в нативном Terminal на Apple Silicon из аккаунта администратора, без sudo.'; exit 1; fi
sudo -v
if [[ ! -x /opt/homebrew/bin/brew ]]; then
 echo 'Installing Homebrew'
 if [[ $EUID -eq 0 ]]; then
  pkgdir=$(/usr/bin/mktemp -d)
  /usr/bin/curl --fail --location --retry 3 --proto '=https' --proto-redir '=https' -o "$pkgdir/Homebrew.pkg" 'https://github.com/Homebrew/brew/releases/download/7.0.19/Homebrew.pkg'
  printf '%s  %s\n' 'd53ad2c9b14c3731d25c92c743062c4f336a542a203d2c6f41559e5ddc5cd3b4' "$pkgdir/Homebrew.pkg" | /usr/bin/shasum -a 256 -c -
  /usr/sbin/pkgutil --check-signature "$pkgdir/Homebrew.pkg"
  /usr/sbin/installer -pkg "$pkgdir/Homebrew.pkg" -target /
  /bin/rm -rf "$pkgdir"
 else
  NONINTERACTIVE=1 /bin/bash -c "$(/usr/bin/curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
 fi
 [[ -x "$BREW" ]] || { echo 'Homebrew installation failed'; exit 1; }
fi
ensure_formulae python poppler tesseract tesseract-lang
for app in ${TUTOR_APPS-thonny visual-studio-code}; do
 if cask_has "$app"; then
  if [[ "${TUTOR_UPDATE_TOOLS:-0}" == 1 ]] && brew_cmd list --cask --versions "$app" >/dev/null 2>&1; then HOMEBREW_NO_AUTO_UPDATE=1 HOMEBREW_NO_INSTALL_CLEANUP=1 brew_cmd upgrade --cask "$app"; else echo "Already installed: $app"; fi
 else HOMEBREW_NO_AUTO_UPDATE=1 HOMEBREW_NO_INSTALL_CLEANUP=1 brew_cmd install --cask "$app" || echo "Не удалось установить $app; установи вручную."; fi
done
PYTHON=/opt/homebrew/bin/python3
[[ -x "$PYTHON" ]] || { echo "Python not found"; exit 1; }
"$PYTHON" -B -c 'import ast; ast.parse(open("tutor.py").read()); ast.parse(open("gateway.py").read())'
/opt/homebrew/bin/tesseract --list-langs | grep -qx rus
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
download() {
 local name="$1" url="$2" minimum="$3"
 local expected actual target
 if ! model_needs_download "$name" "$minimum"; then echo "Already installed: $name"; return; fi
 expected=$("$PYTHON" component_registry.py "$name")
 echo "Скачивание $name"
 target="$TMP/$name"
 if [[ $EUID -eq 0 ]]; then
  /usr/bin/install -d -o root -g wheel -m 700 "$BASE/downloads"
  target="$BASE/downloads/$name"
 fi
 "$PYTHON" download_model.py "$url" "$target" "$name" "${TUTOR_PROGRESS_DIR:-}" "$minimum" --sha256 "$expected"
 [[ $(/usr/bin/stat -f %z "$target") -gt "$minimum" && $(/usr/bin/head -c 4 "$target") == GGUF ]] || return 1
 actual=$(/usr/bin/shasum -a 256 "$target" | /usr/bin/awk '{print $1}')
 [[ -z "$expected" || "$actual" == "$expected" ]] || { echo "Model checksum mismatch"; return 1; }
 "$PYTHON" -c 'from download_model import report; import sys; report(sys.argv[1], sys.argv[2], "installing", int(sys.argv[3]))' "${TUTOR_PROGRESS_DIR:-}" "$name" "$(/usr/bin/stat -f %z "$target")"
 sudo /usr/bin/install -o "$SVC" -g staff -m 400 "$target" "$BASE/private/$name.new"
 if model_valid "$BASE/private/$name" "$minimum" && ! sudo test -e "$BASE/private/$name.previous"; then
  sudo /bin/ln "$BASE/private/$name" "$BASE/private/$name.previous"
 fi
 sudo /bin/mv -f "$BASE/private/$name.new" "$BASE/private/$name"
 rm -f "$target"
 if [[ $EUID -eq 0 ]]; then rm -f "$BASE/downloads/$name".*.part; fi
 if [[ -n "${TUTOR_PROGRESS_DIR:-}" ]]; then rm -f "$TUTOR_PROGRESS_DIR/download.json"; fi
}
PROFILE="${TUTOR_PROFILE:-4B}"
case "$PROFILE" in 2B) MODEL_MIN=1000000000;; 4B) MODEL_MIN=2500000000;; *) echo 'Неизвестный профиль'; exit 1;; esac
sudo -v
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
sudo launchctl bootout "system/$LABEL" 2>/dev/null || true
sudo "$PYTHON" llama_runtime.py "$BASE"
run_service_in "$SVC" "$BASE/private" "$BASE/llama/llama-completion" --version
download "qwen-$PROFILE.gguf" "https://huggingface.co/unsloth/Qwen3.5-$PROFILE-GGUF/resolve/main/Qwen3.5-$PROFILE-Q4_K_M.gguf" "$MODEL_MIN"
download guard.gguf 'https://huggingface.co/QuantFactory/Qwen3Guard-Gen-0.6B-GGUF/resolve/main/Qwen3Guard-Gen-0.6B.Q4_K_M.gguf' 400000000
if [[ "${TUTOR_IMAGE_MODE:-hybrid}" == ocr ]]; then
 echo "Neural OCR only"
elif [[ -x "$BASE/llama/llama-mtmd-cli" ]]; then
 download "mmproj-$PROFILE.gguf" "https://huggingface.co/unsloth/Qwen3.5-$PROFILE-GGUF/resolve/main/mmproj-F16.gguf" 600000000
else echo 'Vision CLI unavailable; neural OCR remains available'; fi
sudo /usr/bin/install -o root -g wheel -m 644 image_analysis.py "$BASE/image_analysis.py"
sudo launchctl bootout "system/$LABEL" 2>/dev/null || true
sudo /usr/bin/install -o root -g wheel -m 644 tutor.py "$BASE/tutor.py"
sudo /usr/bin/install -o root -g wheel -m 644 school_answers.py "$BASE/school_answers.py"
sudo /usr/bin/install -o root -g wheel -m 644 index.html "$BASE/index.html"
sudo /usr/bin/install -d -o root -g wheel -m 755 "$BASE/vscode"
sudo /usr/bin/install -o root -g wheel -m 644 vscode/package.json "$BASE/vscode/package.json"
sudo /usr/bin/install -o root -g wheel -m 644 vscode/extension.js "$BASE/vscode/extension.js"
sudo /usr/bin/install -o root -g wheel -m 755 Install-VSCode.command "$BASE/Install-VSCode.command"
for name in "qwen-$PROFILE.gguf" guard.gguf; do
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
<key>EnvironmentVariables</key><dict><key>HOME</key><string>$BASE/private</string><key>TUTOR_GPU</key><string>99</string><key>TUTOR_LLAMA_BIN</key><string>$BASE/llama</string><key>TUTOR_LANG</key><string>${TUTOR_LANG:-ru}</string><key>TUTOR_IMAGE_MODE</key><string>${TUTOR_IMAGE_MODE:-hybrid}</string></dict>
<key>RunAtLoad</key><true/><key>KeepAlive</key><true/><key>AbandonProcessGroup</key><false/><key>ThrottleInterval</key><integer>15</integer>
<key>StandardOutPath</key><string>/dev/null</string><key>StandardErrorPath</key><string>$BASE/private/gateway.stderr.log</string>
</dict></plist>
EOF
/usr/bin/plutil -lint "$TMP/service.plist"
sudo /usr/bin/install -o root -g wheel -m 644 "$TMP/service.plist" "$PLIST"
sudo launchctl enable "system/$LABEL"
sudo launchctl bootstrap system "$PLIST"
URL=http://127.0.0.1:8765/
if [[ "${TUTOR_EDITION:-legacy}" == openwebui ]]; then URL=http://127.0.0.1:8080/; fi
if [[ "${TUTOR_EDITION:-legacy}" != openwebui || -z "${TUTOR_APP_BUNDLE:-}" ]]; then
 if [[ -n "${TUTOR_APP_BUNDLE:-}" ]]; then
  install_launcher
 elif [[ ! -e '/Applications/ИИ-репетитор.app' ]]; then
  /usr/bin/osacompile -o "$TMP/ИИ-репетитор.app" -e "do shell script \" /usr/bin/open -a Safari $URL\""
  sudo /usr/bin/ditto "$TMP/ИИ-репетитор.app" '/Applications/ИИ-репетитор.app'
  sudo /usr/sbin/chown -R root:wheel '/Applications/ИИ-репетитор.app'
  sudo /bin/chmod -R go-w '/Applications/ИИ-репетитор.app'
 fi
fi
for i in {1..15}; do
 if /usr/bin/curl -fsS --max-time 2 http://127.0.0.1:8765/health; then
  echo; echo "Gateway reachable; checking real chat and moderation."
  if [[ "${TUTOR_EDITION:-legacy}" == openwebui ]]; then
   "$PYTHON" - <<'PY'
import json,urllib.request
body=json.dumps({"model":"studytutor","messages":[{"role":"user","content":"Привет"}]}).encode()
request=urllib.request.Request("http://127.0.0.1:8765/v1/chat/completions",data=body,headers={"Content-Type":"application/json"})
with urllib.request.urlopen(request,timeout=600) as response:
    answer=json.load(response)["choices"][0]["message"]["content"]
if not answer.strip() or answer.startswith(("Не могу показать этот ответ","I cannot show this response")):
    raise RuntimeError("Real chat check failed: safe greeting refused or empty")
print("Real moderated greeting verified",flush=True)
PY
  fi
  if [[ "${TUTOR_EDITION:-legacy}" != openwebui ]]; then /usr/bin/open -a Safari "$URL"; fi
  exit 0
 fi
 sleep 1
done
echo 'Служба не отвечает. Проверь sudo launchctl print system/tech.studytutor.local'
exit 1
