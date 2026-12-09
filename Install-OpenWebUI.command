#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
BASE='/Library/Application Support/StudyTutor'
VENV="$BASE/webui-venv"
DATA="$BASE/webui-data"
LABEL='tech.studytutor.webui'
PLIST="/Library/LaunchDaemons/$LABEL.plist"
WEBUSER='_studywebui'
source ./Install-Preflight.command
if [[ -f ./Install-Control.sh ]]; then source ./Install-Control.sh; fi
trap 'rc=$?; printf "Installation error: line %s (exit %s)\n" "$LINENO" "$rc" >&2' ERR
set -E
if [[ $(uname -s) != Darwin || $(uname -m) != arm64 || ( $EUID -eq 0 && "${TUTOR_GUI_AUTHORIZED:-0}" != 1 ) ]]; then
 echo 'Запустите из Terminal на Apple Silicon, под родителем, без sudo.'; exit 1
fi
LANGUAGE="${TUTOR_LANG:-}"
if [[ -z "$LANGUAGE" ]]; then
 LANGUAGE=$(gui_dialog -e 'set p to choose from list {"Русский", "English"} with title "StudyTutor — Язык / Language" with prompt "Выберите язык / Select language" default items {"Русский"}' -e 'if p is false then error number -128' -e 'if item 1 of p is "English" then return "en"' -e 'return "ru"') || exit 0
fi
[[ "$LANGUAGE" == en || "$LANGUAGE" == ru ]] || exit 1
export TUTOR_LANG="$LANGUAGE"
tr_msg(){ if [[ "$LANGUAGE" == en ]]; then printf '%s\n' "$2"; else printf '%s\n' "$1"; fi; }
echo "StudyTutor $STUDYTUTOR_VERSION — Open WebUI Edition"
progress() {
 if [[ -n "${TUTOR_PROGRESS_DIR:-}" ]]; then printf '%s\t%s\n' "$1" "$2" > "$TUTOR_PROGRESS_DIR/stage.tmp"; mv -f "$TUTOR_PROGRESS_DIR/stage.tmp" "$TUTOR_PROGRESS_DIR/stage"; fi
}
tr_msg 'Свободно на диске (GiB):' 'Available disk space (GiB):'
/bin/df -g / | /usr/bin/tail -1
PROFILE="${TUTOR_PROFILE:-}"
if [[ -z "$PROFILE" ]]; then
 if [[ "$LANGUAGE" == en ]]; then
  PROFILE=$(gui_dialog -e 'set p to choose from list {"2B — lightweight (~1.3 GB)", "4B — higher quality (~2.8 GB)"} with title "Model" with prompt "Choose one model. Start with 2B on 8 GB." default items {"2B — lightweight (~1.3 GB)"}' -e 'if p is false then error number -128' -e 'return text 1 thru 2 of item 1 of p') || exit 0
 else
  PROFILE=$(gui_dialog -e 'set p to choose from list {"2B — экономная (~1.3 ГБ)", "4B — более качественная (~2.8 ГБ)"} with title "Модель" with prompt "Для 8 ГБ начните с 2B." default items {"2B — экономная (~1.3 ГБ)"}' -e 'if p is false then error number -128' -e 'return text 1 thru 2 of item 1 of p') || exit 0
 fi
fi
sudo -v
if [[ "$PROFILE" == AUTO ]]; then PROFILE=$(resolve_profile); fi
[[ "$PROFILE" == 2B || "$PROFILE" == 4B ]] || exit 1
RAM_BYTES=$(/usr/sbin/sysctl -n hw.memsize)
RAM_GIB=$((RAM_BYTES / 1073741824))
if [[ "$PROFILE" == 4B && "$RAM_GIB" -lt 16 ]]; then
 tr_msg "ВНИМАНИЕ: для Qwen3.5 4B рекомендуется 16 ГБ RAM. У вас $RAM_GIB ГиБ. Лучше выбрать 2B." "WARNING: 4B recommends 16 GB RAM. You have $RAM_GIB GiB. Prefer 2B."
 if [[ "${TUTOR_CONFIRMED:-0}" != 1 ]]; then
  gui_dialog -e 'on run argv' -e 'display dialog (item 1 of argv) buttons {"Cancel", "OK"} default button "Cancel" cancel button "Cancel" with icon caution' -e 'end run' "$(tr_msg 'Для 4B рекомендуется 16 ГБ RAM. Продолжить?' '4B recommends 16 GB RAM. Continue?')" >/dev/null || exit 0
 fi
fi
if [[ ${TUTOR_APPS+x} ]]; then
 CASKS="$TUTOR_APPS"
else
 APPS=$(gui_dialog -e 'set p to choose from list {"Thonny — Python (~0.3–0.5 GB)", "VS Code (~0.5–1 GB)"} with title "IDE / Среды разработки" default items {"Thonny — Python (~0.3–0.5 GB)"} with multiple selections allowed and empty selection allowed' -e 'if p is false then error number -128' -e 'return p as text') || exit 0
 CASKS=""
 [[ "$APPS" == *Thonny* ]] && CASKS=thonny || true
 [[ "$APPS" == *"VS Code"* ]] && CASKS="$CASKS visual-studio-code" || true
fi
for app in $CASKS; do [[ "$app" == thonny || "$app" == visual-studio-code ]] || exit 1; done
progress 1 "$(tr_msg 'Проверка установленных компонентов' 'Checking installed components')"
set_update_policy ordinary
if [[ "${TUTOR_ADVANCED:-0}" == 1 && "${TUTOR_UPDATE_CHOICES+x}" == x ]]; then
 set_update_policy advanced "$TUTOR_UPDATE_CHOICES"
elif [[ "${TUTOR_ADVANCED:-0}" == 1 ]] && [[ -f "$BASE/gateway.py" || -f "$BASE/tutor.py" || -d "$VENV" ]]; then
 installed_app=""
 if [[ -f '/Applications/ИИ-репетитор.app/Contents/Info.plist' ]]; then
  installed_app=$(/usr/libexec/PlistBuddy -c 'Print CFBundleShortVersionString' '/Applications/ИИ-репетитор.app/Contents/Info.plist' 2>/dev/null || true)
 fi
 installed_webui=$(webui_version || true)
 inventory=$(printf 'StudyTutor: %s → %s\nOpen WebUI: %s → %s\n%s\n%s\n%s\n' "${installed_app:-?}" "$STUDYTUTOR_VERSION" "${installed_webui:-—}" "$WEBUI_VERSION" "$(model_description qwen-2B.gguf 1000000000)" "$(model_description qwen-4B.gguf 2500000000)" "$(model_description guard.gguf 400000000)")
 if [[ -x "$BREW" ]]; then
  for formula in llama.cpp python python@3.12 uv poppler tesseract tesseract-lang; do
   line=$(HOMEBREW_NO_AUTO_UPDATE=1 brew_cmd list --versions "$formula" 2>/dev/null || true)
   inventory="$inventory"$'\n'"${line:-$formula: —}"
  done
  for app in thonny visual-studio-code; do
   line=$(HOMEBREW_NO_AUTO_UPDATE=1 brew_cmd list --cask --versions "$app" 2>/dev/null || true)
   inventory="$inventory"$'\n'"${line:-$app: —}"
  done
 fi
 printf '%s\n' "$inventory"
 if [[ -n "${TUTOR_PROGRESS_DIR:-}" ]]; then printf '%s\n' "$inventory" > "$TUTOR_PROGRESS_DIR/inventory.tmp"; mv -f "$TUTOR_PROGRESS_DIR/inventory.tmp" "$TUTOR_PROGRESS_DIR/inventory"; fi
 choices=$(gui_dialog -e 'on run argv' -e 'set p to choose from list {"Homebrew / IDE", "GGUF (Qwen + Guard)"} with title "StudyTutor" with prompt (item 1 of argv) with multiple selections allowed and empty selection allowed' -e 'if p is false then error number -128' -e 'return p as text' -e 'end run' "$inventory"$'\n\n'"$(tr_msg 'Без выбора сохраняются установленные версии. Отметьте компоненты для обновления.' 'Leave empty to retain installed versions. Select components to update.')") || exit 130
 set_update_policy advanced "$choices"
fi
refresh_homebrew_if_requested
progress 1 "$(tr_msg 'Проверка локальных компонентов и моделей' 'Checking local components and models')"
backend=0; webui=0; main=0; guard=0; embedding=0; ide=0
backend_ready || backend=1
webui_ready || webui=1
if model_needs_download "qwen-$PROFILE.gguf" "$(model_minimum "$PROFILE")"; then main=1; fi
if model_needs_download guard.gguf 400000000; then guard=1; fi
export TUTOR_IMAGE_MODE="${TUTOR_IMAGE_MODE:-hybrid}"
case "$TUTOR_IMAGE_MODE" in ocr|vision|hybrid) ;; *) exit 1;; esac
vision=0; if [[ "$TUTOR_IMAGE_MODE" != ocr ]] && model_needs_download "mmproj-$PROFILE.gguf" 600000000; then vision=2; fi
ocr=0; [[ -x "$BASE/ocr-venv/bin/python" ]] || ocr=2
embedding_ready || embedding=1
for app in $CASKS; do cask_has "$app" || ide=$((ide+1)); done
NEED=$(additional_gib "$PROFILE" "$backend" "$webui" "$main" "$guard" "$embedding" "$ide")
SPEECH_SIZE=base
[[ "$RAM_GIB" -lt 16 ]] || SPEECH_SIZE=small
NEED=$((NEED+vision+ocr))
if ! sudo test -f "$DATA/whisper-$SPEECH_SIZE/model.bin"; then NEED=$((NEED+1)); fi
if [[ "$TUTOR_UPDATE_TOOLS" == 1 && "$backend" == 0 ]]; then NEED=$((NEED+3)); fi
FREE=$(/bin/df -g "/Library/Application Support" | /usr/bin/awk 'NR==2 {print $4}')
tr_msg "Дополнительно нужно (оценка): $NEED GiB; доступно: $FREE GiB." "Additional space (estimate): $NEED GiB; available: $FREE GiB."
if [[ -n "${TUTOR_PROGRESS_DIR:-}" ]]; then printf '%s\n' "$(tr_msg "Дополнительно нужно: $NEED ГиБ; свободно: $FREE ГиБ" "Additional space: $NEED GiB; available: $FREE GiB")" > "$TUTOR_PROGRESS_DIR/plan"; fi
if (( FREE < NEED )); then tr_msg "Недостаточно места: дополнительно нужно $NEED GiB, доступно $FREE GiB." "Not enough space: $NEED GiB required, $FREE GiB available."; exit 1; fi
if [[ "${TUTOR_CONFIRMED:-0}" != 1 ]]; then
 gui_dialog -e "display dialog \"Qwen $PROFILE; $FREE GiB free / $NEED GiB recommended. Open WebUI + local models + $CASKS\" buttons {\"Cancel\", \"Install\"} default button \"Install\" cancel button \"Cancel\"" >/dev/null || exit 0
fi
tr_msg '[1/5] Шлюз, модели и IDE' '[1/5] Gateway, models and IDEs'
progress 1 "$(tr_msg 'Шлюз, модели и IDE' 'Gateway, models and IDEs')"
# Stop the old controller during installation so a concurrent desktop action
# cannot restart services while their executable files are being replaced.
if [[ -f ./Install-Control.sh ]]; then
 # An update can be launched directly after the old UI failed to quit.
 # Use the NEW fixed controller to stop any live or orphaned workers first.
 if sudo test -d "$BASE" && [[ -x ./studytutor-control && -f ./Control.plist ]] &&
    { sudo test -f "$BASE/studytutor-control" || sudo /bin/launchctl print system/tech.studytutor.local >/dev/null 2>&1 || sudo /bin/launchctl print system/tech.studytutor.webui >/dev/null 2>&1; }; then
  control_register ./studytutor-control ./Control.plist
  "$BASE/studytutor-control" stop
 fi
 control_quiesce
else
 sudo launchctl bootout system/tech.studytutor.control 2>/dev/null || true
fi
TUTOR_EDITION=openwebui TUTOR_PROFILE="$PROFILE" TUTOR_APPS="$CASKS" /bin/bash Install-Backend.command
tr_msg '[2/5] Python 3.12 и зависимости Open WebUI' '[2/5] Python 3.12 and Open WebUI dependencies'
progress 2 "$(tr_msg 'Python и зависимости Open WebUI' 'Python and Open WebUI dependencies')"
ensure_formulae python@3.12 uv
sudo -v
sudo launchctl bootout "system/$LABEL" 2>/dev/null || true
if ! webui_ready; then
 if [[ ! -x "$VENV/bin/python" ]]; then
 sudo /usr/bin/install -d -o "$TUTOR_INSTALL_USER" -g staff -m 755 "$VENV"
else
 sudo /usr/sbin/chown -R "$TUTOR_INSTALL_USER":staff "$VENV"
fi
as_installer "$UV" venv --allow-existing --python "$PY" "$VENV"
as_installer "$UV" pip install --python "$VENV/bin/python" "open-webui==$WEBUI_VERSION"
sudo /usr/sbin/chown -R root:wheel "$VENV"
sudo /bin/chmod -R go-w "$VENV"
else
 tr_msg "Open WebUI уже установлен; пропускаем загрузку пакетов." "Open WebUI already installed; skipping package downloads."
fi
# Separate neural OCR environment: avoid changing the working WebUI dependencies.
progress 2 "$(tr_msg 'Подготовка нейросетевого OCR' 'Preparing neural OCR')"
OCRVENV="$BASE/ocr-venv"
for helper in neural_ocr.py component_registry.py components.json download_model.py; do sudo /usr/bin/install -o root -g wheel -m 644 "$helper" "$BASE/$helper"; done
if [[ ! -x "$OCRVENV/bin/python" ]] || ! "$OCRVENV/bin/python" -c 'from importlib.metadata import version; assert version("rapidocr")=="3.10.0"; import onnxruntime, PIL'; then
 sudo /usr/bin/install -d -o "$TUTOR_INSTALL_USER" -g staff -m 755 "$OCRVENV"
 sudo /usr/sbin/chown -R "$TUTOR_INSTALL_USER":staff "$OCRVENV"
 as_installer "$UV" venv --allow-existing --python "$PY" "$OCRVENV"
 as_installer "$UV" pip install --python "$OCRVENV/bin/python" 'rapidocr==3.10.0' 'onnxruntime>=1.20,<2' pillow
 sudo /usr/sbin/chown -R root:wheel "$OCRVENV"
 sudo /bin/chmod -R go-w "$OCRVENV"
fi
sudo "$OCRVENV/bin/python" "$BASE/neural_ocr.py" --install
run_service_in _studytutor "$BASE/private" /usr/bin/env HOME="$BASE/private" TMPDIR="$BASE/private" "$OCRVENV/bin/python" "$BASE/neural_ocr.py" --self-test
printf '%s\n' "$TUTOR_IMAGE_MODE" | sudo /usr/bin/tee "$BASE/image-mode" >/dev/null
sudo /usr/sbin/chown root:wheel "$BASE/image-mode"
sudo /bin/chmod 644 "$BASE/image-mode"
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
   ADMIN_EMAIL=$(gui_dialog -e 'on run argv' -e 'text returned of (display dialog (item 1 of argv) default answer "" with title "StudyTutor" buttons {"Cancel", "OK"} default button "OK")' -e 'end run' "$(tr_msg 'Email родителя для локального входа (не Apple ID)' 'Parent email for local login (not Apple ID)')") || exit 130
   ADMIN_PASSWORD=$(gui_dialog -e 'on run argv' -e 'text returned of (display dialog (item 1 of argv) default answer "" with hidden answer with title "StudyTutor" buttons {"Cancel", "OK"} default button "OK")' -e 'end run' "$(tr_msg 'Создайте пароль (минимум 12 символов)' 'Create a password (at least 12 characters)')") || exit 130
  else
   read -r -p "$(tr_msg 'Email родителя для локального входа: ' 'Parent email for local login: ')" ADMIN_EMAIL || exit 130
   read -r -s -p "$(tr_msg 'Пароль родителя (минимум 12 символов): ' 'Parent password (at least 12 characters): ')" ADMIN_PASSWORD || exit 130
   echo
  fi
  if [[ "$ADMIN_EMAIL" == *@* && ${#ADMIN_PASSWORD} -ge 12 ]]; then break; fi
  unset ADMIN_PASSWORD
  tr_msg 'Некорректный email или пароль короче 12 символов. Повторите ввод.' 'Invalid email or password shorter than 12 characters. Try again.'
  if [[ -n "${TUTOR_PROGRESS_DIR:-}" ]]; then
   gui_dialog -e 'on run argv' -e 'display alert (item 1 of argv) buttons {"OK"} default button "OK"' -e 'end run' "$(tr_msg 'Проверьте email и пароль (минимум 12 символов).' 'Check email and password (at least 12 characters).')" >/dev/null
  fi
 done
 (umask 077; printf '%s\0%s' "$ADMIN_EMAIL" "$ADMIN_PASSWORD" | "$PY" -c 'import json,sys; e,p=sys.stdin.read().split("\0",1); print(json.dumps({"WEBUI_ADMIN_EMAIL":e,"WEBUI_ADMIN_PASSWORD":p}))' > "$TMP/bootstrap.json")
 unset ADMIN_PASSWORD
 sudo /usr/bin/install -o "$WEBUSER" -g staff -m 600 "$TMP/bootstrap.json" "$DATA/bootstrap.json"
fi
tr_msg '[4/5] Загрузка модели поиска по документам' '[4/5] Downloading document embedding model'
progress 4 "$(tr_msg 'Загрузка модели поиска по документам' 'Downloading document embedding model')"
# Download only at installation time, as the WebUI service user.
# Check the actual service working directory before importing transformers.
run_service_in "$WEBUSER" "$DATA" "$VENV/bin/python" -c 'import os; from pathlib import Path; print("Service cwd:", os.getcwd()); Path("src").resolve(); assert os.access(".", os.W_OK)'
for helper in embedding_model.py speech_model.py component_registry.py components.json download_model.py; do sudo /usr/bin/install -o root -g wheel -m 644 "$helper" "$BASE/$helper"; done
if (( embedding == 0 )); then
 tr_msg "Модель поиска уже установлена; пропускаем загрузку." "Document model already installed; skipping download."
else
 if ! run_service_in "$WEBUSER" "$DATA" /usr/bin/env HOME="$DATA" HF_HOME="$DATA/hf" HF_HUB_DISABLE_TELEMETRY=1 "$VENV/bin/python" "$BASE/embedding_model.py"; then
  if ! embedding_ready; then
   tr_msg "Не удалось подготовить модель поиска по учебникам. Основная модель сохранена. Подробности в журнале." "Could not prepare the document search model. Main model retained. See diagnostics."
   exit 1
  fi
  tr_msg "Не удалось проверить обновление модели поиска; используется локальная копия." "Could not check the document model update; using the local copy."
 fi
fi
progress 4 "$(tr_msg 'Подготовка локального распознавания речи' 'Preparing offline speech recognition')"
if ! "$VENV/bin/python" -c 'import faster_whisper'; then
 sudo /usr/sbin/chown -R "$TUTOR_INSTALL_USER":staff "$VENV"
 as_installer "$UV" pip install --python "$VENV/bin/python" 'faster-whisper>=1.2,<2'
 sudo /usr/sbin/chown -R root:wheel "$VENV"
 sudo /bin/chmod -R go-w "$VENV"
fi
run_service_in "$WEBUSER" "$DATA" /usr/bin/env HOME="$DATA" HF_HOME="$DATA/hf" HF_HUB_DISABLE_TELEMETRY=1 "$VENV/bin/python" "$BASE/speech_model.py" "$DATA/whisper-$SPEECH_SIZE" --install
printf '%s\n' "$SPEECH_SIZE" > "$TMP/speech-profile"
sudo /usr/bin/install -o root -g wheel -m 644 "$TMP/speech-profile" "$BASE/speech-profile"
progress 5 "$(tr_msg 'Запуск и проверка служб' 'Starting and checking services')"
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
<key>RunAtLoad</key><true/><key>KeepAlive</key><true/><key>AbandonProcessGroup</key><false/><key>ThrottleInterval</key><integer>20</integer>
<key>StandardOutPath</key><string>$DATA/webui.stdout.log</string><key>StandardErrorPath</key><string>$DATA/webui.stderr.log</string>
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
  # Worker plists live outside LaunchDaemons, so only the small controller
  # launches at boot. The jobs already loaded by this installer stay loaded
  # until the desktop requests a stop.
  if [[ -x ./studytutor-control && -f ./Control.plist ]]; then
   progress 5 "$(tr_msg 'Настройка управления службами' 'Configuring service lifecycle')"
   sudo /usr/bin/install -d -o root -g wheel -m 755 "$BASE/services"
   for label in tech.studytutor.local tech.studytutor.webui; do
    sudo /usr/bin/install -o root -g wheel -m 644 "/Library/LaunchDaemons/$label.plist" "$BASE/services/$label.plist"
   done
   control_register ./studytutor-control ./Control.plist
   "$BASE/studytutor-control" start
   controlled=0
   for i in {1..15}; do
    if "$BASE/studytutor-control" status | grep -q '^running '; then controlled=1; break; fi
    sleep 1
   done
   [[ "$controlled" == 1 ]] || { echo 'Service controller unavailable'; exit 1; }
   sudo /bin/rm -f /Library/LaunchDaemons/tech.studytutor.local.plist /Library/LaunchDaemons/tech.studytutor.webui.plist
  fi
  install_launcher
  progress 6 "$(tr_msg 'Установка завершена' 'Installation complete')"
  printf '%s\n' "$STUDYTUTOR_VERSION" > "$TMP/installed"
  sudo /usr/bin/install -o root -g wheel -m 644 "$TMP/installed" "$BASE/installed"
  for name in "qwen-$PROFILE.gguf" guard.gguf "mmproj-$PROFILE.gguf"; do sudo /bin/rm -f "$BASE/private/$name.previous" "$BASE/private/$name.new"; done
  if [[ "$TUTOR_UPDATE_TOOLS" == 1 ]]; then HOMEBREW_NO_AUTO_UPDATE=1 brew_cmd cleanup llama.cpp python python@3.12 uv poppler tesseract tesseract-lang || true; fi
  if [[ "${TUTOR_GUI_AUTHORIZED:-0}" != 1 ]]; then /usr/bin/open -a Safari http://127.0.0.1:8080/; fi
  exit 0
 fi
 sleep 2
done
echo 'WebUI не ответил.'
sudo launchctl print "system/$LABEL" 2>&1 || true
sudo /usr/bin/tail -n 40 "$DATA/webui.stderr.log" "$DATA/webui.stdout.log" 2>&1 || true
exit 1
