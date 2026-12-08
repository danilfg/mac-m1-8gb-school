#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
BASE='/Library/Application Support/StudyTutor'
CTL="$BASE/studytutor-control"
PLIST=/Library/LaunchDaemons/tech.studytutor.control.plist
[[ ! -e "$BASE" && ! -e "$PLIST" ]]
for account in _studytutor _studywebui; do
 if /usr/bin/id "$account" >/dev/null 2>&1; then echo "Fixture account already exists"; exit 1; fi
done
WORK=$(mktemp -d)
created=()
cleanup(){
 sudo launchctl bootout system/tech.studytutor.control 2>/dev/null || true
 sudo launchctl bootout system/tech.studytutor.webui 2>/dev/null || true
 sudo launchctl bootout system/tech.studytutor.local 2>/dev/null || true
 sudo rm -f "$PLIST"
 sudo rm -rf "$BASE" "$WORK"
 for account in _studytutor _studywebui; do
  if /usr/bin/id "$account" >/dev/null 2>&1; then sudo dscl . -delete "/Users/$account" || true; fi
 done
}
trap cleanup EXIT
for account in _studytutor _studywebui; do
 used=$(dscl . -list /Users UniqueID | awk '{print $NF}')
 for uid in $(seq 450 499); do
  if ! grep -qx "$uid" <<<"$used"; then break; fi
 done
 sudo dscl . -create "/Users/$account"
 created+=("$account")
 sudo dscl . -create "/Users/$account" UniqueID "$uid"
 sudo dscl . -create "/Users/$account" PrimaryGroupID 20
 sudo dscl . -create "/Users/$account" UserShell /usr/bin/false
 sudo dscl . -create "/Users/$account" NFSHomeDirectory /var/empty
 sudo dscl . -create "/Users/$account" IsHidden 1
done
sudo install -d -o root -g wheel -m 755 "$BASE/services"
clang -O2 -Wall -Wextra macos/StudyTutorControl.c -o "$WORK/studytutor-control"
sudo install -o root -g wheel -m 755 "$WORK/studytutor-control" "$CTL"
for label in tech.studytutor.local tech.studytutor.webui; do
 account=_studytutor
 [[ "$label" != tech.studytutor.webui ]] || account=_studywebui
 cat > "$WORK/job.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>$label</string>
<key>UserName</key><string>$account</string>
<key>ProgramArguments</key><array><string>/bin/sh</string><string>-c</string><string>sleep 600 &amp; wait</string></array>
<key>RunAtLoad</key><true/><key>KeepAlive</key><true/><key>AbandonProcessGroup</key><false/>
</dict></plist>
EOF
 sudo install -o root -g wheel -m 644 "$WORK/job.plist" "$BASE/services/$label.plist"
done
sudo install -o root -g wheel -m 644 macos/Control.plist "$PLIST"
sudo launchctl bootstrap system "$PLIST"
for i in {1..15}; do if "$CTL" status; then break; fi; sleep 1; done
[[ $("$CTL" status) == stopped\ * ]]
# Unprivileged session control, not sudo.
"$CTL" start
sleep 2
[[ $("$CTL" status) == running\ * ]]
pgrep -u _studytutor sleep
pgrep -u _studywebui sleep
if "$CTL" --auto-on; then echo "Unprivileged autostart change succeeded"; exit 1; fi
if "$CTL" arbitrary; then echo "Unexpected command accepted"; exit 1; fi
"$CTL" stop
[[ $("$CTL" status) == stopped\ 0\ 0 ]]
! pgrep -u _studytutor
! pgrep -u _studywebui
sudo "$CTL" --auto-on
sudo launchctl bootout system/tech.studytutor.control
sudo launchctl bootstrap system "$PLIST"
for i in {1..15}; do if [[ $("$CTL" status 2>/dev/null || true) == running\ * ]]; then break; fi; sleep 1; done
[[ $("$CTL" status) == running\ *\ 1 ]]
sudo "$CTL" --auto-off
"$CTL" stop
[[ $("$CTL" status) == stopped\ 0\ 0 ]]
echo 'Native lifecycle: start, full stop, child cleanup, access and boot option verified'
