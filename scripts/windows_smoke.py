"""Windows CI: install native dependencies and start real services, without LLM weights."""
import os
import secrets
import sys
from pathlib import Path
for stream in (sys.stdout,sys.stderr):
    if hasattr(stream,"reconfigure"):stream.reconfigure(encoding="utf-8",errors="backslashreplace")
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/"portable"))
import windows_native as w
if sys.platform!="win32" or os.environ.get("GITHUB_ACTIONS")!="true":
    raise SystemExit("Windows GitHub Actions only")
password=secrets.token_urlsafe(24)
print("::add-mask::"+password,flush=True)
def log(s):print(str(s).replace(password,"[redacted]"),flush=True)
try:
    w.install(ROOT,"2B","en","parent@example.invalid",password,(False,False),log,lambda n,s:log(f"Stage {n}: {s}"),lambda name,n,total:log(f"{name}: {n//1048576} MiB"),smoke=True,root=w.ROOT.with_name("StudyTutorNativeSmoke"))
finally:
    w.stop(log)
    for name in w.TASKS:w.ps("Unregister-ScheduledTask -TaskName "+w.quote(name)+" -Confirm:$false -ErrorAction SilentlyContinue",log,allow=True)
