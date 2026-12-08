#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
source ./Install-Preflight.command
BREW=/usr/bin/true
calls=0
brew_cmd() { [[ "$*" == update ]]; calls=$((calls+1)); }
progress() { :; }
tr_msg() { printf '%s\n' "$2"; }
set_update_policy ordinary
[[ "$TUTOR_UPDATE_TOOLS" == 0 && "$TUTOR_UPDATE_MODELS" == 1 ]]
refresh_homebrew_if_requested
[[ "$calls" == 0 ]]
set_update_policy advanced ''
[[ "$TUTOR_UPDATE_TOOLS" == 0 && "$TUTOR_UPDATE_MODELS" == 0 ]]
refresh_homebrew_if_requested
[[ "$calls" == 0 ]]
set_update_policy advanced 'GGUF (Qwen + Guard)'
[[ "$TUTOR_UPDATE_TOOLS" == 0 && "$TUTOR_UPDATE_MODELS" == 1 ]]
refresh_homebrew_if_requested
[[ "$calls" == 0 ]]
set_update_policy advanced 'Homebrew / IDE'
[[ "$TUTOR_UPDATE_TOOLS" == 1 && "$TUTOR_UPDATE_MODELS" == 0 ]]
refresh_homebrew_if_requested
[[ "$calls" == 1 ]]
set_update_policy advanced 'Homebrew / IDE, GGUF (Qwen + Guard)'
[[ "$TUTOR_UPDATE_TOOLS" == 1 && "$TUTOR_UPDATE_MODELS" == 1 ]]
refresh_homebrew_if_requested
[[ "$calls" == 2 ]]
echo 'Homebrew update policy verified'
