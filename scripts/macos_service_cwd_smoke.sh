#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
source ./Install-Preflight.command
WORK=$(/usr/bin/mktemp -d /tmp/studytutor-cwd.XXXXXX)
trap 'cd /; sudo /bin/rm -rf "$WORK"' EXIT
chmod 755 "$WORK"
mkdir "$WORK/installer" "$WORK/service"
chmod 700 "$WORK/installer" "$WORK/service"
sudo /usr/sbin/chown nobody "$WORK/service"
cd "$WORK/installer"
# Reproduce the actual installation failure: the restricted account cannot
# resolve its inherited current directory.
if sudo -n -H -u nobody /usr/bin/python3 -c 'from pathlib import Path; Path("src").resolve()'; then
 echo "Regression fixture did not reproduce inaccessible cwd"; exit 1
fi
# The exact helper used in installation must move to an accessible, owned directory.
run_service_in nobody "$WORK/service" /usr/bin/python3 -c 'import os,sys; from pathlib import Path; assert os.getuid()!=0; assert Path.cwd()==Path(sys.argv[1]).resolve(); Path("src").resolve(); Path("probe").write_text("ok"); print("Restricted service cwd verified")' "$WORK/service"
test "$(sudo /bin/cat "$WORK/service/probe")" = ok
