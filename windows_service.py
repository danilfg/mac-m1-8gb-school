"""Run one native Windows component as the restricted LocalService task."""
import os, runpy, sys, traceback
from datetime import datetime, timezone
from pathlib import Path
base=Path(__file__).resolve().parent
data=base/"webui-data"
private=base/"private"
mode=sys.argv[1]
if mode not in ("gateway.py","webui_start.py"):raise SystemExit(2)

def contain_descendants():
    import ctypes
    from ctypes import wintypes as w
    k=ctypes.WinDLL("kernel32",use_last_error=True)
    class Basic(ctypes.Structure):
        _fields_=[("PerProcessUserTimeLimit",ctypes.c_longlong),("PerJobUserTimeLimit",ctypes.c_longlong),("LimitFlags",w.DWORD),("MinimumWorkingSetSize",ctypes.c_size_t),("MaximumWorkingSetSize",ctypes.c_size_t),("ActiveProcessLimit",w.DWORD),("Affinity",ctypes.c_size_t),("PriorityClass",w.DWORD),("SchedulingClass",w.DWORD)]
    class IO(ctypes.Structure):
        _fields_=[(name,ctypes.c_ulonglong) for name in ("ReadOperationCount","WriteOperationCount","OtherOperationCount","ReadTransferCount","WriteTransferCount","OtherTransferCount")]
    class Extended(ctypes.Structure):
        _fields_=[("BasicLimitInformation",Basic),("IoInfo",IO)]+[(name,ctypes.c_size_t) for name in ("ProcessMemoryLimit","JobMemoryLimit","PeakProcessMemoryUsed","PeakJobMemoryUsed")]
    k.CreateJobObjectW.argtypes=[ctypes.c_void_p,w.LPCWSTR];k.CreateJobObjectW.restype=w.HANDLE
    k.GetCurrentProcess.restype=w.HANDLE
    k.SetInformationJobObject.argtypes=[w.HANDLE,ctypes.c_int,ctypes.c_void_p,w.DWORD]
    k.AssignProcessToJobObject.argtypes=[w.HANDLE,w.HANDLE]
    k.CloseHandle.argtypes=[w.HANDLE]
    job=k.CreateJobObjectW(None,None)
    if not job:raise ctypes.WinError(ctypes.get_last_error())
    limits=Extended();limits.BasicLimitInformation.LimitFlags=0x2000 # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not k.SetInformationJobObject(job,9,ctypes.byref(limits),ctypes.sizeof(limits)) or not k.AssignProcessToJobObject(job,k.GetCurrentProcess()):
        error=ctypes.get_last_error();k.CloseHandle(job);raise ctypes.WinError(error)
    return job

# Do not close this handle until the process exits: Windows then terminates
# remaining model/OCR descendants even on a forced scheduler stop.
_JOB=contain_descendants()

def watch_stop_event():
    import ctypes
    from ctypes import wintypes as w
    import threading
    k=ctypes.WinDLL("kernel32",use_last_error=True)
    a=ctypes.WinDLL("advapi32",use_last_error=True)
    class SecurityAttributes(ctypes.Structure):
        _fields_=[("nLength",w.DWORD),("lpSecurityDescriptor",ctypes.c_void_p),("bInheritHandle",w.BOOL)]
    a.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes=[w.LPCWSTR,w.DWORD,ctypes.POINTER(ctypes.c_void_p),ctypes.POINTER(w.DWORD)]
    a.ConvertStringSecurityDescriptorToSecurityDescriptorW.restype=w.BOOL
    k.CreateEventW.argtypes=[ctypes.POINTER(SecurityAttributes),w.BOOL,w.BOOL,w.LPCWSTR];k.CreateEventW.restype=w.HANDLE
    k.LocalFree.argtypes=[ctypes.c_void_p];k.LocalFree.restype=ctypes.c_void_p
    k.WaitForSingleObject.argtypes=[w.HANDLE,w.DWORD];k.WaitForSingleObject.restype=w.DWORD
    sd=ctypes.c_void_p()
    # Ordinary users can signal the fixed stop event, not change its ACL.
    if not a.ConvertStringSecurityDescriptorToSecurityDescriptorW("D:P(A;;GA;;;SY)(A;;GA;;;BA)(A;;GA;;;LS)(A;;0x2;;;BU)",1,ctypes.byref(sd),None):
        raise ctypes.WinError(ctypes.get_last_error())
    attrs=SecurityAttributes(ctypes.sizeof(SecurityAttributes),sd,False)
    name="Global\\StudyTutor-Stop-"+("Gateway" if mode=="gateway.py" else "WebUI")
    try:
        event=k.CreateEventW(ctypes.byref(attrs),False,False,name)
        if not event:raise ctypes.WinError(ctypes.get_last_error())
    finally:k.LocalFree(sd)
    def watch():
        if k.WaitForSingleObject(event,0xffffffff)==0:
            # Exiting the actual worker closes its job handle and ends descendants.
            # SQLite transactions recover normally on process exit.
            os._exit(0)
    threading.Thread(target=watch,daemon=True,name="StudyTutor-stop").start()
    return event

_STOP_EVENT=watch_stop_event()
os.environ.update(TUTOR_PRIVATE=str(private),TUTOR_BIN=str(base/"llama"),TUTOR_OCR=str(base/"ocr"/"tesseract.exe"),TESSDATA_PREFIX=str(base/"ocr"/"tessdata"),TUTOR_GPU="0",TUTOR_BIND="127.0.0.1",TUTOR_MODEL_FILE=(base/"model-name").read_text().strip(),TUTOR_LANG=(base/"language").read_text().strip(),HOME=str(data),HF_HOME=str(data/"hf"),TEMP=str(private),TMP=str(private),PYTHONDONTWRITEBYTECODE="1")
# Append logs across retries and keep the task process as the actual service.
# Redirect before loading the application so import failures are captured too.
with (data/(mode+".log")).open("a",encoding="utf-8",buffering=1) as log:
    sys.stdout=sys.stderr=log
    print("\n--- service start",datetime.now(timezone.utc).isoformat(),mode,"---",flush=True)
    try:
        os.chdir(data if mode=="webui_start.py" else base)
        sys.argv=[str(base/mode)]
        runpy.run_path(str(base/mode),run_name="__main__")
    except SystemExit as exc:
        print("Service exit:",exc.code,flush=True)
        raise
    except BaseException:
        traceback.print_exc(file=log)
        raise
    finally:
        log.flush()
