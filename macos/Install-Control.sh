#!/bin/bash
# Called only by the authorized installer. No model or user-data changes.
CONTROL_LABEL=tech.studytutor.control
CONTROL_PLIST=/Library/LaunchDaemons/tech.studytutor.control.plist
CONTROL_BASE='/Library/Application Support/StudyTutor'
CONTROL_SOCKET=/var/run/tech.studytutor.control.sock

control_diagnostics() {
 sudo /bin/launchctl print "system/$CONTROL_LABEL" 2>&1 || true
 sudo /bin/launchctl print-disabled system 2>&1 | /usr/bin/grep -F "$CONTROL_LABEL" || true
 sudo /bin/ls -ld "$CONTROL_BASE" "$CONTROL_PLIST" "$CONTROL_BASE/studytutor-control" "$CONTROL_SOCKET" "$CONTROL_BASE/control.sock" 2>&1 || true
 sudo /usr/bin/log show --last 3m --style compact --predicate 'process == "launchd" AND eventMessage CONTAINS[c] "tech.studytutor.control"' 2>&1 | /usr/bin/tail -n 40 || true
}

control_quiesce() {
 # bootout is idempotent only when absence is verified. Don't remove a live socket.
 if sudo /bin/launchctl print "system/$CONTROL_LABEL" >/dev/null 2>&1; then
  sudo /bin/launchctl bootout "system/$CONTROL_LABEL" || true
 fi
 local i
 for i in {1..20}; do
  if ! sudo /bin/launchctl print "system/$CONTROL_LABEL" >/dev/null 2>&1; then break; fi
  sleep 1
 done
 if sudo /bin/launchctl print "system/$CONTROL_LABEL" >/dev/null 2>&1; then
  echo 'Old StudyTutor controller is still registered; refusing to replace it.' >&2
  control_diagnostics
  return 1
 fi
 # launchd can leave a bound Unix socket pathname after an aborted upgrade.
 # Remove ONLY the two fixed endpoints, and only if they are actual sockets.
 # Neither symlinks nor regular files are accepted.
 local path
 for path in "$CONTROL_SOCKET" "$CONTROL_BASE/control.sock"; do
  if sudo test -L "$path"; then
   echo "Unexpected symlink at control endpoint: $path" >&2; return 1
  elif sudo test -S "$path"; then
   echo "Removing stale controller socket: $path"
   sudo /bin/rm -f "$path" || return 1
  elif sudo test -e "$path"; then
   echo "Unexpected non-socket at control endpoint: $path" >&2; return 1
  fi
 done
}

# The administrator has already authorized installation of this app.
# macOS install(1) can preserve the download quarantine on its own helper
# and plist. Normalize ONLY those installed files, never the source bundle,
# other downloads, models or global Gatekeeper settings.
control_prepare_installed_files() {
 local path attrs
 for path in "$CONTROL_BASE/studytutor-control" "$CONTROL_PLIST"; do
  if sudo test -L "$path" || ! sudo test -f "$path"; then
   echo "Invalid installed controller file: $path" >&2; return 1
  fi
  attrs=$(sudo /usr/bin/xattr "$path") || return 1
  if printf '%s\n' "$attrs" | /usr/bin/grep -qx 'com.apple.quarantine'; then
   echo "Normalizing download quarantine on authorized controller file: $path"
   sudo /usr/bin/xattr -d com.apple.quarantine "$path" || return 1
  fi
  attrs=$(sudo /usr/bin/xattr "$path") || return 1
  if printf '%s\n' "$attrs" | /usr/bin/grep -qx 'com.apple.quarantine'; then
   echo "Controller quarantine remains: $path" >&2; return 1
  fi
 done
 /usr/bin/codesign --verify --strict "$CONTROL_BASE/studytutor-control" || return 1
 /usr/bin/plutil -lint "$CONTROL_PLIST" || return 1
}

control_register() {
 local binary="$1" plist="$2" attempt i
 # Verify the packaged executable before authorizing its installed copy.
 /usr/bin/codesign --verify --strict "$binary" || return 1
 /usr/bin/plutil -lint "$plist" || return 1
 control_quiesce || return 1
 sudo /usr/bin/install -o root -g wheel -m 755 "$binary" "$CONTROL_BASE/studytutor-control" || return 1
 sudo /usr/bin/install -o root -g wheel -m 644 "$plist" "$CONTROL_PLIST" || return 1
 control_prepare_installed_files || return 1
 sudo /bin/launchctl enable "system/$CONTROL_LABEL" || return 1
 for attempt in 1 2 3; do
  echo "Registering StudyTutor controller (attempt $attempt/3)"
  if sudo /bin/launchctl bootstrap system "$CONTROL_PLIST"; then
   for i in {1..15}; do
    if "$CONTROL_BASE/studytutor-control" status; then return 0; fi
    sleep 1
   done
  fi
  control_diagnostics
  control_quiesce || return 1
  sleep 2
 done
 echo 'StudyTutor controller registration failed; worker plists and data retained.' >&2
 return 1
}
