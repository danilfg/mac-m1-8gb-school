#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
BASE='/Library/Application Support/StudyTutor'
VENV="$BASE/webui-venv"
DATA="$BASE/webui-data"
LABEL='tech.studytutor.webui'
PLIST="/Library/LaunchDaemons/$LABEL.plist"
WEBUSER='_studywebui'
if [[ $(uname -s) != Darwin || $(uname -m) != arm64 || $EUID -eq 0 ]]; then
 echo 'Запустите из Terminal на Apple Silicon, под родителем, без sudo.'; exit 1
fi
LANGUAGE="${TUTOR_LANG:-}"
if [[ -z "$LANGUAGE" ]]; then
 LANGUAGE=$(/usr/bin/osascript -e 'set p to choose from list {"Русский", "English"} with title "StudyTutor — Язык / Language" with prompt "Выберите язык / Select language" default items {"Русский"}' -e 'if p is false then error number -128' -e 'if item 1 of p is "English" then return "en"' -e 'return "ru"') || exit 0
fi
[[ "$LANGUAGE" == en || "$LANGUAGE" == ru ]] || exit 1
export TUTOR_LANG="$LANGUAGE"
tr_msg(){ if [[ "$LANGUAGE" == en ]]; then printf '%s\n' "$2"; else printf '%s\n' "$1"; fi; }
echo 'StudyTutor 0.6.0 — Open WebUI Edition'
progress() {
 if [[ -n "${TUTOR_PROGRESS_DIR:-}" ]]; then printf '%s\t%s\n' "$1" "$2" > "$TUTOR_PROGRESS_DIR/stage.tmp"; mv -f "$TUTOR_PROGRESS_DIR/stage.tmp" "$TUTOR_PROGRESS_DIR/stage"; fi
}
tr_msg 'Свободно на диске (GiB):' 'Available disk space (GiB):'
/bin/df -g / | /usr/bin/tail -1
PROFILE="${TUTOR_PROFILE:-}"
if [[ -z "$PROFILE" ]]; then
 if [[ "$LANGUAGE" == en ]]; then
  PROFILE=$(/usr/bin/osascript -e 'set p to choose from list {"2B — lightweight (~1.3 GB)", "4B — higher quality (~2.8 GB)"} with title "Model" with prompt "Choose one model. Start with 2B on 8 GB." default items {"2B — lightweight (~1.3 GB)"}' -e 'if p is false then error number -128' -e 'return text 1 thru 2 of item 1 of p') || exit 0
 else
  PROFILE=$(/usr/bin/osascript -e 'set p to choose from list {"2B — экономная (~1.3 ГБ)", "4B — более качественная (~2.8 ГБ)"} with title "Модель" with prompt "Для 8 ГБ начните с 2B." default items {"2B — экономная (~1.3 ГБ)"}' -e 'if p is false then error number -128' -e 'return text 1 thru 2 of item 1 of p') || exit 0
 fi
fi
[[ "$PROFILE" == 2B || "$PROFILE" == 4B ]] || exit 1
RAM_BYTES=$(/usr/sbin/sysctl -n hw.memsize)
RAM_GIB=$((RAM_BYTES / 1073741824))
if [[ "$PROFILE" == 4B && "$RAM_GIB" -lt 16 ]]; then
 tr_msg "ВНИМАНИЕ: для Qwen3.5 4B рекомендуется 16 ГБ RAM. У вас $RAM_GIB ГиБ. Лучше выбрать 2B." "WARNING: 4B recommends 16 GB RAM. You have $RAM_GIB GiB. Prefer 2B."
 if [[ "${TUTOR_CONFIRMED:-0}" != 1 ]]; then
  /usr/bin/osascript -e 'on run argv' -e 'display dialog (item 1 of argv) buttons {"Cancel", "OK"} default button "Cancel" cancel button "Cancel" with icon caution' -e 'end run' "$(tr_msg 'Для 4B рекомендуется 16 ГБ RAM. Продолжить?' '4B recommends 16 GB RAM. Continue?')" >/dev/null || exit 0
 fi
fi
if [[ ${TUTOR_APPS+x} ]]; then
 CASKS="$TUTOR_APPS"
else
 APPS=$(/usr/bin/osascript -e 'set p to choose from list {"Thonny — Python (~0.3–0.5 GB)", "VS Code (~0.5–1 GB)"} with title "IDE / Среды разработки" default items {"Thonny — Python (~0.3–0.5 GB)"} with multiple selections allowed and empty selection allowed' -e 'if p is false then error number -128' -e 'return p as text') || exit 0
 CASKS=""
 [[ "$APPS" == *Thonny* ]] && CASKS=thonny || true
 [[ "$APPS" == *"VS Code"* ]] && CASKS="$CASKS visual-studio-code" || true
fi
for app in $CASKS; do [[ "$app" == thonny || "$app" == visual-studio-code ]] || exit 1; done
FREE=$(/bin/df -g / | /usr/bin/awk 'NR==2 {print $4}')
NEED=20
[[ "$PROFILE" == 4B ]] && NEED=22
[[ "$CASKS" == *visual-studio-code* ]] && NEED=$((NEED+1))
tr_msg "Рекомендуемый запас: $NEED GiB; доступно: $FREE GiB." "Recommended free space: $NEED GiB; available: $FREE GiB."
if (( FREE < NEED )); then tr_msg 'Недостаточно места.' 'Not enough free disk space.'; exit 1; fi
if [[ "${TUTOR_CONFIRMED:-0}" != 1 ]]; then
 /usr/bin/osascript -e "display dialog \"Qwen $PROFILE; $FREE GiB free / $NEED GiB recommended. Open WebUI + local models + $CASKS\" buttons {\"Cancel\", \"Install\"} default button \"Install\" cancel button \"Cancel\"" >/dev/null || exit 0
fi
tr_msg '[1/5] Шлюз, модели и IDE' '[1/5] Gateway, models and IDEs'
progress 1 "$(tr_msg 'Шлюз, модели и IDE' 'Gateway, models and IDEs')"
TUTOR_EDITION=openwebui TUTOR_PROFILE="$PROFILE" TUTOR_APPS="$CASKS" /bin/bash Install-Backend.command
BREW=/opt/homebrew/bin/brew
tr_msg '[2/5] Python 3.12 и зависимости Open WebUI' '[2/5] Python 3.12 and Open WebUI dependencies'
progress 2 "$(tr_msg 'Python и зависимости Open WebUI' 'Python and Open WebUI dependencies')"
"$BREW" install python@3.12 uv
PY=/opt/homebrew/opt/python@3.12/bin/python3.12
UV=/opt/homebrew/bin/uv
sudo -v
sudo launchctl bootout "system/$LABEL" 2>/dev/null || true
if [[ ! -x "$VENV/bin/python" ]]; then
 sudo /usr/bin/install -d -o "$(id -un)" -g staff -m 755 "$VENV"
else
 sudo /usr/sbin/chown -R "$(id -un)":staff "$VENV"
fi
"$UV" venv --allow-existing --python "$PY" "$VENV"
"$UV" pip install --python "$VENV/bin/python" 'open-webui==0.13.5'
sudo /usr/sbin/chown -R root:wheel "$VENV"
sudo /bin/chmod -R go-w "$VENV"
tr_msg '[3/5] Локальная учётная запись и настройки' '[3/5] Local service account and configuration'
progress 3 "$(tr_msg 'Локальная учётная запись родителя' 'Local parent account')"
if ! /usr/bin/id "$WEBUSER" >/dev/null 2>&1; then
 USED=$(/usr/bin/dscl . -list /Users UniqueID | /usr/bin/awk '{print $NF}')
 UID_NEW=''
 for i in $(/usr/bin/seq 450 499); do if ! /usr/bin/grep -qx "$i" <<<"$USED"; then UID_NEW=$i; break; fi; done
 [[ -n "$UID_NEW" ]] || { echo 'Нет свободного UID'; exit 1; }
 sudo /usr/bin/dscl . -create /Users/$WEBUSER
 sudo /usr/bin/dscl . -create /Users/$WEBUSER UniqueID "$UID_NEW"
 sudo /usr/bin/dscl . -create /Users/$WEBUSER PrimaryGroupID 20
 sudo /usr/bin/dscl . -create /Users/$WEBUSER RealName 'StudyTutor WebUI'
 sudo /usr/bin/dscl . -create /Users/$WEBUSER UserShell /usr/bin/false
 sudo /usr/bin/dscl . -create /Users/$WEBUSER NFSHomeDirectory "$DATA"
 sudo /usr/bin/dscl . -create /Users/$WEBUSER IsHidden 1
 sudo /usr/bin/dscl . -create /Users/$WEBUSER Password '*'
fi
sudo /usr/bin/install -d -o "$WEBUSER" -g staff -m 700 "$DATA"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
# Bootstrap admin credentials are stored outside Git, in a protected file.
# Parent can remove the file after successful first login.
if ! sudo test -f "$DATA/webui.db" && ! sudo test -f "$DATA/bootstrap.json"; then
 while true; do
  if [[ -n "${TUTOR_PROGRESS_DIR:-}" ]]; then
   progress 3 "$(tr_msg 'Введите email и пароль в открывшихся окнах' 'Enter email and password in the dialogs')"
   ADMIN_EMAIL=$(/usr/bin/osascript -e 'on run argv' -e 'text returned of (display dialog (item 1 of argv) default answer "" with title "StudyTutor" buttons {"Cancel", "OK"} default button "OK")' -e 'end run' "$(tr_msg 'Email родителя для локального входа (не Apple ID)' 'Parent email for local login (not Apple ID)')") || exit 130
   ADMIN_PASSWORD=$(/usr/bin/osascript -e 'on run argv' -e 'text returned of (display dialog (item 1 of argv) default answer "" with hidden answer with title "StudyTutor" buttons {"Cancel", "OK"} default button "OK")' -e 'end run' "$(tr_msg 'Создайте пароль (минимум 12 символов)' 'Create a password (at least 12 characters)')") || exit 130
  else
   read -r -p "$(tr_msg 'Email родителя для локального входа: ' 'Parent email for local login: ')" ADMIN_EMAIL || exit 130
   read -r -s -p "$(tr_msg 'Пароль родителя (минимум 12 символов): ' 'Parent password (at least 12 characters): ')" ADMIN_PASSWORD || exit 130
   echo
  fi
  if [[ "$ADMIN_EMAIL" == *@* && ${#ADMIN_PASSWORD} -ge 12 ]]; then break; fi
  unset ADMIN_PASSWORD
  tr_msg 'Некорректный email или пароль короче 12 символов. Повторите ввод.' 'Invalid email or password shorter than 12 characters. Try again.'
  if [[ -n "${TUTOR_PROGRESS_DIR:-}" ]]; then
   /usr/bin/osascript -e 'on run argv' -e 'display alert (item 1 of argv) buttons {"OK"} default button "OK"' -e 'end run' "$(tr_msg 'Проверьте email и пароль (минимум 12 символов).' 'Check email and password (at least 12 characters).')" >/dev/null
  fi
 done
 (umask 077; printf '%s\0%s' "$ADMIN_EMAIL" "$ADMIN_PASSWORD" | "$PY" -c 'import json,sys; e,p=sys.stdin.read().split("\0",1); print(json.dumps({"WEBUI_ADMIN_EMAIL":e,"WEBUI_ADMIN_PASSWORD":p}))' > "$TMP/bootstrap.json")
 unset ADMIN_PASSWORD
 sudo /usr/bin/install -o "$WEBUSER" -g staff -m 600 "$TMP/bootstrap.json" "$DATA/bootstrap.json"
fi
tr_msg '[4/5] Загрузка модели поиска по документам' '[4/5] Downloading document embedding model'
progress 4 "$(tr_msg 'Загрузка модели поиска по документам' 'Downloading document embedding model')"
# Download only at installation time, as the WebUI service user.
sudo -u "$WEBUSER" env HOME="$DATA" HF_HOME="$DATA/hf" "$VENV/bin/python" -c 'from sentence_transformers import SentenceTransformer; SentenceTransformer("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", device="cpu")'
sudo /usr/bin/install -o root -g wheel -m 644 webui_start.py "$BASE/webui_start.py"
printf '%s\n' "$LANGUAGE" > "$TMP/language"
sudo /usr/bin/install -o root -g wheel -m 644 "$TMP/language" "$BASE/language"
cat > "$TMP/webui.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>$LABEL</string>
<key>ProgramArguments</key><array><string>$VENV/bin/python</string><string>$BASE/webui_start.py</string></array>
<key>UserName</key><string>$WEBUSER</string>
<key>WorkingDirectory</key><string>$DATA</string>
<key>RunAtLoad</key><true/><key>KeepAlive</key><true/><key>ThrottleInterval</key><integer>20</integer>
<key>StandardOutPath</key><string>/dev/null</string><key>StandardErrorPath</key><string>/dev/null</string>
</dict></plist>
EOF
/usr/bin/plutil -lint "$TMP/webui.plist"
sudo /usr/bin/install -o root -g wheel -m 644 "$TMP/webui.plist" "$PLIST"
sudo launchctl enable "system/$LABEL"
sudo launchctl bootstrap system "$PLIST"
tr_msg '[5/5] Проверка служб' '[5/5] Checking services'
progress 5 "$(tr_msg 'Запуск и проверка служб' 'Starting and checking services')"
for i in {1..120}; do
 if /usr/bin/curl -fsS --max-time 2 http://127.0.0.1:8080/health >/dev/null; then
  tr_msg 'Open WebUI отвечает. Размер каталога:' 'Open WebUI is ready. Installation directory size:'
  sudo /usr/bin/du -sh "$BASE"
  tr_msg 'Войдите как родитель и проверьте разрешения по README.' 'Sign in as parent and verify permissions using README.'
  progress 6 "$(tr_msg 'Установка завершена' 'Installation complete')"
  sudo /usr/bin/touch "$BASE/installed"
  /usr/bin/open -a Safari http://127.0.0.1:8080/
  exit 0
 fi
 sleep 2
done
echo 'WebUI не ответил. Проверьте sudo launchctl print system/tech.studytutor.webui'
exit 1
