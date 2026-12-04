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
echo 'StudyTutor 0.3 — Open WebUI Edition'
echo 'Свободно на диске (GiB):'
/bin/df -g / | /usr/bin/tail -1
PROFILE=$(/usr/bin/osascript <<'APPLESCRIPT'
set picked to choose from list {"2B — экономный, модель ~1.3 ГБ", "4B — качественнее, модель ~2.8 ГБ"} with title "ИИ-репетитор: модель" with prompt "Выберите одну модель. Для M1 / 8 ГБ начните с 2B." default items {"2B — экономный, модель ~1.3 ГБ"} OK button name "Далее" cancel button name "Отмена"
if picked is false then error number -128
return text 1 thru 2 of (item 1 of picked)
APPLESCRIPT
) || exit 0
APPS=$(/usr/bin/osascript <<'APPLESCRIPT'
set picked to choose from list {"Thonny — Python (~0.3–0.5 ГБ)", "VS Code — программирование (~0.5–1 ГБ)"} with title "Дополнительные приложения" with prompt "Выберите нужное; можно снять выделение. Основная модель, модератор и Open WebUI обязательны." default items {"Thonny — Python (~0.3–0.5 ГБ)"} with multiple selections allowed and empty selection allowed OK button name "Далее" cancel button name "Отмена"
if picked is false then error number -128
set AppleScript's text item delimiters to linefeed
return picked as text
APPLESCRIPT
) || exit 0
CASKS=""
[[ "$APPS" == *Thonny* ]] && CASKS="thonny" || true
[[ "$APPS" == *"VS Code"* ]] && CASKS="$CASKS visual-studio-code" || true
FREE=$(/bin/df -g / | /usr/bin/awk 'NR==2 {print $4}')
NEED=20
[[ "$PROFILE" == 4B ]] && NEED=22
[[ "$CASKS" == *visual-studio-code* ]] && NEED=$((NEED+1))
echo "План: Open WebUI, llama.cpp, OCR, PDF, Qwen $PROFILE, Qwen3Guard; IDE: $CASKS"
echo "Рекомендуемый запас на установку: $NEED GiB; доступно: $FREE GiB."
echo 'Оценка включает временные файлы и запас, а не только итоговый размер. Учебники и кэш увеличивают объём.'
if (( FREE < NEED )); then echo 'Недостаточно места для консервативного порога. Освободите место и повторите.'; exit 1; fi
/usr/bin/osascript -e "display dialog \"Модель: $PROFILE. Свободно: $FREE GiB. Рекомендуемый запас: $NEED GiB. Установка Open WebUI и выбранных приложений. Ход загрузки — в Terminal.\" with title \"Подтверждение установки\" buttons {\"Отмена\", \"Установить\"} default button \"Установить\" cancel button \"Отмена\"" >/dev/null || exit 0
echo '[1/5] Установка локального шлюза, моделей и IDE'
TUTOR_EDITION=openwebui TUTOR_PROFILE="$PROFILE" TUTOR_APPS="$CASKS" /bin/bash Install-Backend.command
BREW=/opt/homebrew/bin/brew
echo '[2/5] Python 3.12 и зависимости Open WebUI'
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
echo '[3/5] Локальная учётная запись и настройки'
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
 read -r -p 'Email родителя для локального входа (не отправляется в облако): ' ADMIN_EMAIL
 read -r -s -p 'Придумайте отдельный пароль родителя (минимум 12 символов): ' ADMIN_PASSWORD; echo
 [[ "$ADMIN_EMAIL" == *@* && ${#ADMIN_PASSWORD} -ge 12 ]] || { echo 'Проверьте email и пароль'; exit 1; }
 (umask 077; printf '%s\0%s' "$ADMIN_EMAIL" "$ADMIN_PASSWORD" | "$PY" -c 'import json,sys; e,p=sys.stdin.read().split("\0",1); print(json.dumps({"WEBUI_ADMIN_EMAIL":e,"WEBUI_ADMIN_PASSWORD":p}))' > "$TMP/bootstrap.json")
 unset ADMIN_PASSWORD
 sudo /usr/bin/install -o "$WEBUSER" -g staff -m 600 "$TMP/bootstrap.json" "$DATA/bootstrap.json"
fi
echo '[4/5] Загрузка локальной модели поиска по документам'
# Download only at installation time, as the WebUI service user.
sudo -u "$WEBUSER" env HOME="$DATA" HF_HOME="$DATA/hf" "$VENV/bin/python" -c 'from sentence_transformers import SentenceTransformer; SentenceTransformer("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", device="cpu")'
sudo /usr/bin/install -o root -g wheel -m 644 webui_start.py "$BASE/webui_start.py"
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
echo '[5/5] Проверка служб'
for i in {1..120}; do
 if /usr/bin/curl -fsS --max-time 2 http://127.0.0.1:8080/health >/dev/null; then
  echo 'Open WebUI отвечает. Размер установленного каталога:'
  sudo /usr/bin/du -sh "$BASE"
  echo 'Войдите как родитель, создайте обычного пользователя и выполните проверку разрешений из инструкции.'
  /usr/bin/open -a Safari http://127.0.0.1:8080/
  exit 0
 fi
 sleep 2
done
echo 'WebUI не ответил. Проверьте sudo launchctl print system/tech.studytutor.webui'
exit 1
