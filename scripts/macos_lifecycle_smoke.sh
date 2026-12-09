#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
BASE='/Library/Application Support/StudyTutor'
CTL="$BASE/studytutor-control"
PLIST=/Library/LaunchDaemons/tech.studytutor.control.plist
source macos/Install-Control.sh
[[ ! -e "$BASE" && ! -e "$PLIST" && ! -e "$CONTROL_SOCKET" ]]
for account in _studytutor _studywebui; do
 if /usr/bin/id "$account" >/dev/null 2>&1; then echo "Fixture account already exists"; exit 1; fi
done
WORK=$(mktemp -d)
created=()
cleanup(){
 sudo launchctl bootout system/tech.studytutor.control 2>/dev/null || true
 sudo launchctl bootout system/tech.studytutor.webui 2>/dev/null || true
 sudo launchctl bootout system/tech.studytutor.local 2>/dev/null || true
 sudo rm -f "$PLIST" "$CONTROL_SOCKET"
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
/usr/bin/codesign --force --sign - "$WORK/studytutor-control"
cp macos/Control.plist "$WORK/Control.plist"
# Simulate a downloaded archive: both resources carry the quarantine flag.
for file in "$WORK/studytutor-control" "$WORK/Control.plist"; do
 /usr/bin/xattr -w com.apple.quarantine '0081;00000000;StudyTutorCI;' "$file"
done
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
control_register "$WORK/studytutor-control" "$WORK/Control.plist"
[[ $("$CTL" status) == stopped\ * ]]
# Also exercise explicitly contaminated destinations, independent of whether
# this particular macOS install(1) copies extended attributes.
control_quiesce
for file in "$CTL" "$PLIST"; do
 sudo /usr/bin/xattr -w com.apple.quarantine '0081;00000000;StudyTutorCI;' "$file"
done
sudo /usr/bin/xattr -w tech.studytutor.ci preserved "$PLIST"
control_prepare_installed_files
for file in "$CTL" "$PLIST"; do
 if sudo /usr/bin/xattr -p com.apple.quarantine "$file" >/dev/null 2>&1; then
  echo "Quarantine remains on installed file: $file"; exit 1
 fi
done
[[ $(sudo /usr/bin/xattr -p tech.studytutor.ci "$PLIST") == preserved ]]
for file in "$WORK/studytutor-control" "$WORK/Control.plist"; do
 /usr/bin/xattr -p com.apple.quarantine "$file" >/dev/null
done
sudo /bin/launchctl bootstrap system "$PLIST"
[[ $("$CTL" status) == stopped\ * ]]
echo 'Downloaded controller quarantine recovery verified; source and unrelated attributes preserved'
# Unprivileged session control, not sudo.
"$CTL" start
sleep 2
[[ $("$CTL" status) == running\ * ]]
pgrep -u _studytutor sleep
pgrep -u _studywebui sleep
if "$CTL" --auto-on; then echo "Unprivileged autostart change succeeded"; exit 1; fi
if "$CTL" arbitrary; then echo "Unexpected command accepted"; exit 1; fi
# An escaped dedicated-service process models a worker surviving launchd.
sudo -u _studywebui /usr/bin/nohup /bin/sh -c 'trap "" TERM; exec sleep 600' </dev/null >/dev/null 2>&1 &
sleep 1
"$CTL" stop
[[ $("$CTL" status) == stopped\ 0\ 0 ]]
! pgrep -u _studytutor
! pgrep -u _studywebui
# Upgrade an installed controller while both worker jobs remain loaded.
"$CTL" start
control_register "$WORK/studytutor-control" "$WORK/Control.plist"
[[ $("$CTL" status) == running\ * ]]
# Reproduce abandoned socket pathnames from an interrupted installation.
control_quiesce
sudo /usr/bin/python3 - "$CONTROL_SOCKET" "$BASE/control.sock" <<'PY'
import os,socket,sys
for path in sys.argv[1:]:
    assert not os.path.lexists(path), path
    with socket.socket(socket.AF_UNIX) as s:
        s.bind(path)
PY
[[ -S "$CONTROL_SOCKET" && -S "$BASE/control.sock" ]]
control_register "$WORK/studytutor-control" "$WORK/Control.plist"
[[ $("$CTL" status) == running\ * ]]
[[ ! -e "$BASE/control.sock" ]]
# Regular files are never deleted as stale endpoints.
control_quiesce
sudo /usr/bin/touch "$CONTROL_SOCKET"
if control_quiesce; then echo 'Unexpected regular file accepted'; exit 1; fi
[[ -f "$CONTROL_SOCKET" ]]
sudo /bin/rm "$CONTROL_SOCKET"
control_register "$WORK/studytutor-control" "$WORK/Control.plist"
"$CTL" stop
echo 'Controller upgrade, stale socket recovery and non-socket protection verified'
sudo "$CTL" --auto-on
control_register "$WORK/studytutor-control" "$WORK/Control.plist"
for i in {1..15}; do if [[ $("$CTL" status 2>/dev/null || true) == running\ * ]]; then break; fi; sleep 1; done
[[ $("$CTL" status) == running\ *\ 1 ]]
sudo "$CTL" --auto-off
"$CTL" stop
[[ $("$CTL" status) == stopped\ 0\ 0 ]]
echo 'Native lifecycle: start, full stop, child cleanup, access and boot option verified'
