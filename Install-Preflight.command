#!/bin/bash
STUDYTUTOR_VERSION=0.8.12
WEBUI_VERSION=0.13.5
# Never ask Homebrew questions on stdin. The native wizard uses SecurityAgent.
export HOMEBREW_NO_ASK=1 NONINTERACTIVE=1 HOMEBREW_NO_AUTO_UPDATE=1 HOMEBREW_NO_INSTALL_CLEANUP=1
if [[ $EUID -eq 0 ]]; then
 [[ -n "${TUTOR_INSTALL_USER:-}" && "$TUTOR_INSTALL_USER" != root ]] || { echo "Missing installer account"; exit 1; }
 [[ "$(/usr/bin/dsmemberutil checkmembership -U "$TUTOR_INSTALL_USER" -G admin)" == *"is a member"* ]] || { echo "Administrator account required"; exit 1; }
 INSTALL_HOME=$(/usr/bin/dscl . -read "/Users/$TUTOR_INSTALL_USER" NFSHomeDirectory | /usr/bin/sed 's/^NFSHomeDirectory: //')
 [[ -d "$INSTALL_HOME" ]] || exit 1
else
 TUTOR_INSTALL_USER=$(/usr/bin/id -un)
 INSTALL_HOME="$HOME"
fi
# Always leave the installer's private working directory BEFORE dropping privileges.
# The child changes to its own accessible working directory with its own permissions.
run_service_in() (
 local account="$1" directory="$2"
 shift 2
 cd / || exit 1
 /usr/bin/sudo -n -H -u "$account" /bin/sh -c 'cd "$1" || exit 1; shift; exec "$@"' studytutor-service "$directory" "$@"
)
as_installer() {
 if [[ $EUID -eq 0 ]]; then
  run_service_in "$TUTOR_INSTALL_USER" "$INSTALL_HOME" /usr/bin/env HOME="$INSTALL_HOME" HOMEBREW_NO_ASK=1 NONINTERACTIVE=1 HOMEBREW_NO_AUTO_UPDATE="${HOMEBREW_NO_AUTO_UPDATE:-}" HOMEBREW_NO_INSTALL_CLEANUP="${HOMEBREW_NO_INSTALL_CLEANUP:-}" "$@" </dev/null
 else "$@" </dev/null; fi
}
gui_dialog() {
 if [[ $EUID -eq 0 ]]; then
  /bin/launchctl asuser "$(/usr/bin/id -u "$TUTOR_INSTALL_USER")" /usr/bin/sudo -n -H -u "$TUTOR_INSTALL_USER" /usr/bin/osascript "$@"
 else /usr/bin/osascript "$@"; fi
}
brew_cmd() { as_installer "$BREW" "$@"; }

# Ordinary installs/updates repair missing dependencies only. Updating
# the entire Homebrew installation is an explicit advanced action.
set_update_policy() {
 local selection="$1"
 export TUTOR_UPDATE_TOOLS=0 TUTOR_UPDATE_MODELS=1
 if [[ "$selection" == advanced ]]; then
  TUTOR_UPDATE_MODELS=0
  local choices="${2:-}"
  [[ "$choices" != *Homebrew* ]] || TUTOR_UPDATE_TOOLS=1
  [[ "$choices" != *GGUF* ]] || TUTOR_UPDATE_MODELS=1
 fi
}

refresh_homebrew_if_requested() {
 if [[ "${TUTOR_UPDATE_TOOLS:-0}" == 1 && -x "$BREW" ]]; then
  progress 1 "$(tr_msg 'Проверка обновлений Homebrew' 'Checking Homebrew updates')"
  brew_cmd update || tr_msg 'Не удалось обновить индекс Homebrew; используются локальные сведения.' 'Could not update Homebrew index; using local metadata.'
 else
  tr_msg 'Обновление Homebrew пропущено: используются установленные зависимости.' 'Homebrew refresh skipped: keeping installed dependencies.'
 fi
}

BREW=/opt/homebrew/bin/brew
PY=/opt/homebrew/opt/python@3.12/bin/python3.12
UV=/opt/homebrew/bin/uv
model_minimum() { case "$1" in 2B) echo 1000000000;; 4B) echo 2500000000;; *) return 1;; esac; }
model_valid() {
 local path="$1" minimum="$2" size
 sudo test -f "$path" && sudo test ! -L "$path" || return 1
 size=$(sudo /usr/bin/stat -f %z "$path") || return 1
 [[ "$size" =~ ^[0-9]+$ && "$size" -gt "$minimum" ]] || return 1
 [[ $(sudo /usr/bin/head -c 4 "$path") == GGUF ]]
}
brew_has() { [[ -x "$BREW" ]] && [[ -n $(HOMEBREW_NO_AUTO_UPDATE=1 brew_cmd list --versions "$1" 2>/dev/null) ]]; }
cask_has() {
 case "$1" in
  thonny) [[ -d /Applications/Thonny.app || -d "$INSTALL_HOME/Applications/Thonny.app" ]] && return 0;;
  visual-studio-code) [[ -d "/Applications/Visual Studio Code.app" || -d "$INSTALL_HOME/Applications/Visual Studio Code.app" ]] && return 0;;
 esac
 [[ -x "$BREW" ]] && [[ -n $(HOMEBREW_NO_AUTO_UPDATE=1 brew_cmd list --cask --versions "$1" 2>/dev/null) ]]
}
ensure_formulae() {
 local formula
 for formula in "$@"; do
  if brew_has "$formula"; then
   if [[ "${TUTOR_UPDATE_TOOLS:-0}" == 1 ]]; then HOMEBREW_NO_AUTO_UPDATE=1 HOMEBREW_NO_INSTALL_CLEANUP=1 brew_cmd upgrade "$formula"
   else echo "Already installed: $formula"; fi
  else HOMEBREW_NO_AUTO_UPDATE=1 HOMEBREW_NO_INSTALL_CLEANUP=1 brew_cmd install "$formula"; fi
 done
}
backend_ready() {
 local formula
 for formula in python poppler tesseract tesseract-lang python@3.12 uv; do brew_has "$formula" || return 1; done
 [[ -x "$BASE/llama/llama-completion" && -x "$PY" && -x "$UV" ]]
}
webui_version() { "$VENV/bin/python" -c 'import importlib.metadata as m; print(m.version("open-webui"))' 2>/dev/null; }
webui_ready() { [[ -x "$VENV/bin/python" && -x "$VENV/bin/open-webui" ]] && [[ $(webui_version) == "$WEBUI_VERSION" ]]; }
embedding_ready() {
 local revision snapshot
 [[ -x "$VENV/bin/python" ]] && /usr/bin/id "$WEBUSER" >/dev/null 2>&1 || return 1
 revision=$("$PY" -c 'from component_registry import component; print(component("minilm.safetensors")["revision"])') || return 1
 snapshot="$DATA/hf/hub/models--sentence-transformers--paraphrase-multilingual-MiniLM-L12-v2/snapshots/$revision"
 run_service_in "$WEBUSER" "$DATA" /usr/bin/env HOME="$DATA" HF_HOME="$DATA/hf" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 "$VENV/bin/python" -c 'import sys; from sentence_transformers import SentenceTransformer; model=SentenceTransformer(sys.argv[1],device="cpu",local_files_only=True); assert model.encode(["test"]).shape==(1,384)' "$snapshot" >/dev/null 2>&1
}
additional_gib() {
 local profile="$1" backend="$2" webui="$3" main="$4" guard="$5" embedding="$6" ide="$7" need
 if [[ "$backend$webui$main$guard$embedding" == 11111 ]]; then
  need=20; [[ "$profile" != 4B ]] || need=22
  if (( ide > 1 )); then need=$((need+ide-1)); fi
  echo "$need"; return
 fi
 need=$((2 + 6*backend + 8*webui + 2*guard + 2*embedding + ide))
 if [[ "$main" == 1 ]]; then
  if [[ "$profile" == 4B ]]; then need=$((need+6)); else need=$((need+3)); fi
 fi
 echo "$need"
}
resolve_profile() {
 local active p
 active=$(sudo /usr/bin/readlink "$BASE/private/model.gguf" 2>/dev/null || true)
 case "$active" in
  qwen-2B.gguf|qwen-4B.gguf)
   p="${active#qwen-}"; p="${p%.gguf}"
   if model_valid "$BASE/private/$active" "$(model_minimum "$p")"; then echo "$p"; return; fi;;
 esac
 if model_valid "$BASE/private/qwen-2B.gguf" "$(model_minimum 2B)"; then echo 2B
 elif model_valid "$BASE/private/qwen-4B.gguf" "$(model_minimum 4B)"; then echo 4B
 else echo 2B; fi
}
model_url() {
 case "$1" in
  guard.gguf) echo 'https://huggingface.co/QuantFactory/Qwen3Guard-Gen-0.6B-GGUF/resolve/main/Qwen3Guard-Gen-0.6B.Q4_K_M.gguf';;
  qwen-2B.gguf|qwen-4B.gguf) local p="${1#qwen-}"; p="${p%.gguf}"; echo "https://huggingface.co/unsloth/Qwen3.5-$p-GGUF/resolve/main/Qwen3.5-$p-Q4_K_M.gguf";;
  *) return 1;;
 esac
}
remote_sha() {
 /usr/bin/curl -fsSI --max-time 15 --proto '=https' "$1" | /usr/bin/awk 'tolower($1)=="x-linked-etag:" {gsub(/["\r]/,"",$2); if(length($2)==64 && $2 ~ /^[0-9a-f]+$/) print $2}' | /usr/bin/head -1
}
locked_model_sha() {
 local python
 for python in /opt/homebrew/bin/python3 /usr/bin/python3; do
  if [[ -x "$python" ]]; then "$python" component_registry.py "$1" && return 0; fi
 done
 return 1
}
model_needs_download() {
 local file="$1" minimum="$2" expected actual
 model_valid "$BASE/private/$file" "$minimum" || return 0
 [[ "${TUTOR_UPDATE_MODELS:-0}" == 1 ]] || return 1
 expected=$(locked_model_sha "$file" || true)
 if [[ -z "$expected" ]]; then echo "Could not check upstream revision: $file; retaining existing weights" >&2; return 1; fi
 actual=$(sudo /usr/bin/shasum -a 256 "$BASE/private/$file" | /usr/bin/awk '{print $1}') || return 0
 [[ "$actual" != "$expected" ]]
}
model_description() {
 local file="$1" minimum="$2" digest
 if model_valid "$BASE/private/$file" "$minimum"; then
  digest=$(sudo /usr/bin/shasum -a 256 "$BASE/private/$file" | /usr/bin/awk '{print substr($1,1,12)}') || digest="?"
  printf '%s: %s MiB (GGUF, SHA256 %s…)\n' "$file" "$(( $(sudo /usr/bin/stat -f %z "$BASE/private/$file") / 1048576 ))" "$digest"
 else printf '%s: not installed / не установлена\n' "$file"; fi
}

# Replace the application bundle instead of merging stale resources into it.
install_launcher() {
 local target='/Applications/ИИ-репетитор.app' source="${TUTOR_APP_BUNDLE:-}" stage
 [[ -n "$source" && -d "$source/Contents/MacOS" ]] || return 0
 [[ "$source" != "$target" ]] || return 0
 stage=$(sudo /usr/bin/mktemp -d '/Applications/.StudyTutor-install.XXXXXX') || return 1
 if ! sudo /usr/bin/ditto "$source" "$stage/new.app" ||
    ! sudo /usr/sbin/chown -R root:wheel "$stage/new.app" ||
    ! sudo /bin/chmod -R go-w "$stage/new.app" ||
    ! sudo /usr/bin/codesign --verify --deep --strict "$stage/new.app"; then
  sudo /bin/rm -rf "$stage"; return 1
 fi
 if [[ -e "$target" || -L "$target" ]]; then
  if ! sudo /bin/mv "$target" "$stage/old.app"; then sudo /bin/rm -rf "$stage"; return 1; fi
 fi
 if ! sudo /bin/mv "$stage/new.app" "$target"; then
  if [[ -e "$stage/old.app" || -L "$stage/old.app" ]]; then sudo /bin/mv "$stage/old.app" "$target" || return 1; fi
  sudo /bin/rm -rf "$stage"; return 1
 fi
 sudo /bin/rm -rf "$stage"
}
