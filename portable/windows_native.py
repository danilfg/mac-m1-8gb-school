"""Native Windows installation. No Docker, WSL or hypervisor."""
import ctypes, hashlib, json, os, re, shutil, subprocess, sys, time, urllib.request, urllib.error, zipfile
from pathlib import Path
import component_registry as registry
import download_model as model_transfer

ROOT=Path(os.environ.get("ProgramFiles",r"C:\Program Files"))/"StudyTutor"
URL="http://127.0.0.1:8080/"
TASKS=("StudyTutor-Gateway","StudyTutor-WebUI")
LLAMA="https://github.com/ggml-org/llama.cpp/releases/download/b12142/llama-b12142-bin-win-cpu-x64.zip"
LLAMA_SHA="93662f543833e6b2965305d92e4aba44166bb9cc9b76d55fff0d731508765c91"
UV="https://github.com/astral-sh/uv/releases/download/0.13.10/uv-x86_64-pc-windows-msvc.zip"
OCR="https://github.com/tesseract-ocr/tesseract/releases/download/5.5.3/tesseract-ocr-w64-setup-5.5.3.20260724.exe"
OCR_SHA="bee9e3434bd94fd65387d9be28cd467a41f61b1275383b55b0f59a1331270ae4"
UV_SHA="297b3881fe1adfb922becc2c1613202abb41dc83ea5ff43d472aa087ca1f8683"
CREATE_NO_WINDOW=0x08000000

def admin():
    return bool(ctypes.windll.shell32.IsUserAnAdmin())

def elevate():
    exe=sys.executable
    args=subprocess.list2cmdline(["--setup"] if getattr(sys,"frozen",False) else [str(Path(sys.argv[0]).resolve()),"--setup"])
    return ctypes.windll.shell32.ShellExecuteW(None,"runas",exe,args,None,1)>32

def request(url, data=None, timeout=10):
    # Local health and login must not use a system proxy.
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    req=urllib.request.Request(url,data=data,headers={"Content-Type":"application/json"} if data else {})
    with opener.open(req,timeout=timeout) as response:return json.load(response)

def healthy():
    try:return bool(request(URL+"health",timeout=1).get("status"))
    except Exception:return False

def run(args,log,env=None,allow=False):
    proc=subprocess.Popen(args if isinstance(args,str) else [str(x) for x in args],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace",creationflags=CREATE_NO_WINDOW)
    for line in proc.stdout: log(line.rstrip())
    rc=proc.wait()
    if rc and not allow:raise RuntimeError(f"{Path(str(args[0])).name if not isinstance(args,str) else 'installer'}: exit {rc}")
    return rc

def ps(script,log,allow=False):
    import base64
    encoded=base64.b64encode(script.encode("utf-16le")).decode("ascii")
    return run(["powershell.exe","-NoProfile","-NonInteractive","-EncodedCommand",encoded],log,allow=allow)

def quote(s):return "'"+str(s).replace("'","''")+"'"

def model_valid(p, minimum):
    try:
        if not p.is_file() or p.stat().st_size < minimum:return False
        with p.open("rb") as file:return file.read(4)==b"GGUF"
    except OSError:return False

def upstream_sha(url):
    try:
        req=urllib.request.Request(url,method="HEAD",headers={"User-Agent":"StudyTutor/0.8.12"})
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self,*args,**kwargs):return None
        try:
            with urllib.request.build_opener(NoRedirect()).open(req,timeout=15) as response:etag=response.headers.get("x-linked-etag","")
        except urllib.error.HTTPError as response:etag=response.headers.get("x-linked-etag","")
        etag=etag.strip('"')
        return etag if re.fullmatch("[0-9a-f]{64}",etag) else None
    except Exception:return None

def speech_size():
    class Memory(ctypes.Structure):
        _fields_=[("length",ctypes.c_ulong),("load",ctypes.c_ulong)]+[(k,ctypes.c_ulonglong) for k in ("total","available","page_total","page_available","virtual_total","virtual_available","extended")]
    try:
        m=Memory();m.length=ctypes.sizeof(m)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)) and round(m.total/1073741824)>=16:return "small"
    except (AttributeError,OSError):pass
    return "base"

def required_space(profile, extras, root=ROOT, update_models=True,image_mode="hybrid"):
    if not (root/"installed").exists():return (24 if profile=="2B" else 26)+int(extras[1])-(2 if image_mode=="ocr" else 0)
    need=2+(0 if (root/"ocr-venv"/"Scripts"/"python.exe").is_file() else 2)+(0 if image_mode=="ocr" or model_valid(root/"private"/("mmproj-"+profile+".gguf"),600000000) else 2)
    for path,extra in ((root/"uv"/"uv.exe",1),(root/"llama"/"llama-completion.exe",2),(root/"ocr"/"tesseract.exe",1),(root/"webui-venv"/"Scripts"/"python.exe",8)):
        if not path.exists():need+=extra
    for name,minimum,extra in (("qwen-"+profile+".gguf",1000000000 if profile=="2B" else 2500000000,2 if profile=="2B" else 4),("guard.gguf",400000000,1)):
        if update_models or not model_valid(root/"private"/name,minimum):need+=extra
    return need+sum(bool(x) for x in extras)+int(not (root/"webui-data"/("whisper-"+speech_size())/"model.bin").is_file())

def download(url,dest,log,progress,sha=None,minimum=1,update=False):
    dest=Path(dest);dest.parent.mkdir(parents=True,exist_ok=True)
    def valid(p):
        if not p.is_file() or p.stat().st_size<minimum:return False
        if p.suffix==".gguf":
            with p.open("rb") as f:
                if f.read(4)!=b"GGUF":return False
        if sha:
            with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()==sha
        return True
    if dest.suffix==".gguf":
        if not update and model_valid(dest,minimum):log("Cached: "+dest.name);return
        locked=registry.component(dest.name)
        sha=locked["sha256"]
    if valid(dest):log("Cached: "+dest.name);return
    if dest.name in ("uv.zip","llama.zip"):
        locked=registry.component(dest.name)
        if locked["sha256"] != sha:raise RuntimeError("Runtime lock mismatch")
        model_transfer.download_locked(dest.name,dest,callback=lambda phase,count,total: progress(dest.name,count,total) if phase=="downloading" else None,log=log)
        if not valid(dest):raise RuntimeError("Invalid runtime archive")
        return
    if dest.suffix==".gguf":
        target=dest.with_name(dest.name+".download")
        model_transfer.download_locked(dest.name,target,callback=lambda phase,count,total: progress(dest.name,count,total) if phase=="downloading" else None,log=log)
        if not model_valid(target,minimum):raise RuntimeError("Invalid model")
        if model_valid(dest,minimum):
            backup=dest.with_name(dest.name+".previous")
            if not backup.exists():os.link(dest,backup)
        target.replace(dest)
        progress(dest.name,dest.stat().st_size,dest.stat().st_size)
        return
    temp=dest.with_name(dest.name+".part")
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"StudyTutor/0.6"}),timeout=60) as response,temp.open("wb") as file:
        total=int(response.headers.get("Content-Length","0"));count=0;last=0
        while chunk:=response.read(1024*1024):
            file.write(chunk);count+=len(chunk)
            if count-last>=8*1024*1024:
                progress(dest.name,count,total);last=count
        if total and count!=total:raise RuntimeError("Incomplete download: "+dest.name)
    if dest.suffix==".gguf":
        with temp.open("rb") as f:
            if f.read(4)!=b"GGUF":raise RuntimeError("Invalid GGUF")
    if not valid(temp):raise RuntimeError("Invalid download: "+dest.name)
    if dest.suffix==".gguf" and model_valid(dest,minimum):
        backup=dest.with_name(dest.name+".previous")
        if not backup.exists():os.link(dest,backup)
    temp.replace(dest)
    progress(dest.name,count,total)

def unpack(archive,target):
    target.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        for item in z.infolist():
            if not (target/item.filename).resolve().is_relative_to(target.resolve()):raise RuntimeError("Invalid archive")
        z.extractall(target)

def acl(path,log,private=False):
    # Locale-independent SIDs; no ordinary-user write access. Service account is LocalService.
    path.mkdir(parents=True,exist_ok=True)
    if path.is_symlink() or getattr(path.stat(),"st_file_attributes",0)&0x400:raise RuntimeError("Reparse point not allowed")
    args=["icacls",path,"/inheritance:r","/grant:r","*S-1-5-18:(OI)(CI)F","*S-1-5-32-544:(OI)(CI)F","*S-1-5-19:(OI)(CI)"+("M" if private else "RX")]
    if not private:args+=["*S-1-5-32-545:(OI)(CI)RX"]
    else:args+=["/remove:g","*S-1-5-32-545","*S-1-5-11","*S-1-1-0"]
    run(args,log)

def stop(log):
    for name in TASKS:ps("Stop-ScheduledTask -TaskName "+quote(name)+" -ErrorAction SilentlyContinue",log,allow=True)

def register(root,python,log):
    # Scheduled tasks run with restricted LocalService, not SYSTEM or an admin.
    for name,script in zip(TASKS,("gateway.py","webui_start.py")):
        argument='-u "'+str(root/"windows_service.py")+'" '+script
        code="$ErrorActionPreference='Stop'; $a=New-ScheduledTaskAction -Execute "+quote(python)+" -Argument "+quote(argument)+" -WorkingDirectory "+quote(root)+"; $account=([System.Security.Principal.SecurityIdentifier]'S-1-5-19').Translate([System.Security.Principal.NTAccount]).Value; $p=New-ScheduledTaskPrincipal -UserId $account -LogonType ServiceAccount -RunLevel Limited; $s=New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries; Register-ScheduledTask -TaskName "+quote(name)+" -Action $a -Principal $p -Settings $s -Force | Out-Null; Start-ScheduledTask -TaskName "+quote(name)
        ps(code,log)
        # Builtin Users may read/run/end only these two fixed LocalService
        # tasks, never replace their actions, principal or security descriptor.
        ps("$ErrorActionPreference='Stop'; $s=New-Object -ComObject 'Schedule.Service'; $s.Connect(); $t=$s.GetFolder('\\').GetTask("+quote(name)+"); $d=$t.GetSecurityDescriptor(4); if($d -notmatch '\\(A;;GRGX;;;BU\\)'){$t.SetSecurityDescriptor($d+'(A;;GRGX;;;BU)',0)}",log)


def session_command(action):
    if action not in ("start","stop","status"):raise ValueError("Invalid service action")
    names="@("+",".join(quote(n) for n in TASKS)+")"
    script="$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; $s=New-Object -ComObject 'Schedule.Service'; $s.Connect(); $f=$s.GetFolder('\\'); $names="+names+"; "
    if action=="start":
        script+="foreach($name in $names){$t=$f.GetTask($name); if($t.State -ne 4 -and $t.State -ne 2){$null=$t.Run($null)}}"
    elif action=="stop":
        script+="[array]::Reverse($names); foreach($name in $names){$t=$f.GetTask($name); if($t.State -eq 4 -or $t.State -eq 2){$t.Stop(0)}}"
    else:
        script+="$states=@(foreach($name in $names){[int]($f.GetTask($name).State)}); if(@($states | Where-Object {$_ -eq 4}).Count -eq 2){[Console]::WriteLine('running')} elseif(@($states | Where-Object {$_ -eq 4 -or $_ -eq 2}).Count -eq 0){[Console]::WriteLine('stopped')} else{[Console]::WriteLine('partial')}"
    import base64
    encoded=base64.b64encode(script.encode("utf-16le")).decode("ascii")
    p=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-EncodedCommand",encoded],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace",creationflags=CREATE_NO_WINDOW,timeout=45)
    if p.returncode:raise RuntimeError("Service control failed: "+p.stdout.strip()[-1000:])
    output=p.stdout.strip()
    if action=="status":
        states=[line.strip() for line in output.splitlines() if line.strip() in ("running","stopped","partial")]
        if len(states)!=1:raise RuntimeError("Unexpected scheduler status: "+output[-1000:])
        return states[0]
    return output


def signal_worker_stop(name):
    from ctypes import wintypes as w
    k=ctypes.WinDLL("kernel32",use_last_error=True)
    k.OpenEventW.argtypes=[w.DWORD,w.BOOL,w.LPCWSTR];k.OpenEventW.restype=w.HANDLE
    k.SetEvent.argtypes=[w.HANDLE];k.SetEvent.restype=w.BOOL
    k.CloseHandle.argtypes=[w.HANDLE]
    event=k.OpenEventW(0x0002,False,"Global\\StudyTutor-Stop-"+name)
    if not event:
        if ctypes.get_last_error()==2:return False
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if not k.SetEvent(event):raise ctypes.WinError(ctypes.get_last_error())
        return True
    finally:k.CloseHandle(event)


def listening(port):
    import socket
    try:
        with socket.create_connection(("127.0.0.1",port),timeout=1):return True
    except OSError:return False


def session_start():
    session_command("start")
    wait("http://127.0.0.1:8765/health",180)
    wait(URL+"health",180)


def session_stop():
    # Signal the real Python processes before ending scheduler instances.
    # This avoids leaving the venv redirector's child alive.
    for name in ("WebUI","Gateway"):
        signal_worker_stop(name)
    for i in range(30):
        ports=[p for p in (8080,8765) if listening(p)]
        status=session_command("status")
        if status=="stopped" and not ports:return
        if i in (4,14):
            for name in ("WebUI","Gateway"):signal_worker_stop(name)
            session_command("stop")
        time.sleep(1)
    raise RuntimeError(f"StudyTutor services did not stop completely: scheduler={status}, listening ports={ports}")


def wait(url,seconds=300):
    deadline=time.monotonic()+seconds
    last=None
    while time.monotonic()<deadline:
        try:return request(url,timeout=3)
        except Exception as exc:last=exc;time.sleep(2)
    raise RuntimeError("Local service unavailable: "+url+"; last error: "+str(last))

def patch_webui_windows(venv,log):
    """Apply a narrow, idempotent compatibility fix to the pinned upstream version."""
    managed=venv/"Lib"/"site-packages"/"open_webui"/"utils"/"machines"/"managed.py"
    source=managed.read_text(encoding="utf-8")
    old="RUN_DIR = Path(tempfile.mkdtemp(prefix='open-webui-', dir='/tmp'))"
    new="RUN_DIR = Path(tempfile.mkdtemp(prefix='open-webui-'))"
    if source.count(old)==1 and new not in source:
        managed.write_text(source.replace(old,new),encoding="utf-8")
        log("Applied Open WebUI Windows temporary directory compatibility fix.")
    elif source.count(new)==1 and old not in source:
        log("Open WebUI Windows compatibility fix already applied.")
    else:
        raise RuntimeError("Unexpected Open WebUI managed.py; review pinned version compatibility")

def install(base,profile,lang,email,password,extras,log,stage,progress,smoke=False,root=ROOT,update_models=True,image_mode="hybrid"):
    if not admin():raise RuntimeError("Administrator approval is required.")
    if image_mode not in ("ocr","vision","hybrid"):raise ValueError("Invalid image mode")
    if profile not in ("2B","4B") or lang not in ("ru","en"):raise ValueError("Invalid selection")
    root=Path(root);acl(root,log)
    private=root/"private";data=root/"webui-data";cache=root/"downloads"
    for folder in (private,data,cache):acl(folder,log,True)
    existing_account=(data/"webui.db").exists() and not smoke
    stop(log)
    stage(1,"Python / llama.cpp / OCR")
    for name in ("tutor.py","gateway.py","school_answers.py","webui_start.py","windows_service.py","embedding_model.py","speech_model.py","neural_ocr.py","image_analysis.py","component_registry.py","components.json","download_model.py"):shutil.copy2(base/name,root/name)
    uvdir=root/"uv";uvexe=uvdir/"uv.exe"
    if not uvexe.exists():
        archive=cache/"uv.zip";download(UV,archive,log,progress,UV_SHA);unpack(archive,uvdir)
        if not uvexe.exists():shutil.copy2(next(uvdir.rglob("uv.exe")),uvexe)
    env=os.environ.copy();env.update(PYTHONUTF8="1",PYTHONIOENCODING="utf-8",UV_PYTHON_INSTALL_DIR=str(root/"python"),UV_CACHE_DIR=str(cache/"uv-cache"),UV_LINK_MODE="copy",UV_NO_CONFIG="1")
    venv=root/"webui-venv";python=venv/"Scripts"/"python.exe"
    if not python.exists():run([uvexe,"venv","--python","3.12","--managed-python",venv],log,env)
    stage(2,"Open WebUI")
    version_check=subprocess.run([str(python),"-c","import importlib.metadata as m,sys; sys.exit(m.version('open-webui')!='0.13.5')"],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=CREATE_NO_WINDOW)
    if version_check.returncode:run([uvexe,"pip","install","--python",python,"open-webui==0.13.5"],log,env)
    else:log("Open WebUI 0.13.5 already installed")
    patch_webui_windows(venv,log)
    ocrvenv=root/"ocr-venv";ocrpython=ocrvenv/"Scripts"/"python.exe"
    if not ocrpython.exists():run([uvexe,"venv","--python","3.12","--managed-python",ocrvenv],log,env)
    check=subprocess.run([str(ocrpython),"-c","from importlib.metadata import version; assert version('rapidocr')=='3.10.0'; import onnxruntime,PIL"],creationflags=CREATE_NO_WINDOW,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    if check.returncode:run([uvexe,"pip","install","--python",ocrpython,"rapidocr==3.10.0","onnxruntime>=1.20,<2","pillow"],log,env)
    run([ocrpython,root/"neural_ocr.py","--install"],log,env)
    run([ocrpython,root/"neural_ocr.py","--self-test"],log,env)
    (root/"image-mode").write_text(image_mode,encoding="ascii")
    (data/"static").mkdir(exist_ok=True)
    binaries=root/"llama";llama=binaries/"llama-completion.exe"
    if not llama.exists():
        archive=cache/"llama.zip";download(LLAMA,archive,log,progress,LLAMA_SHA);unpack(archive,binaries)
        found=next(binaries.rglob("llama-completion.exe"))
        if found.parent!=binaries:
            for file in found.parent.iterdir():
                if file.is_file():shutil.copy2(file,binaries/file.name)
    run([llama,"--version"],log)
    ocrdir=root/"ocr";ocr=ocrdir/"tesseract.exe"
    if not ocr.exists():
        archive=cache/"tesseract.exe";download(OCR,archive,log,progress,OCR_SHA)
        # NSIS silent installation; /D must be the final argument.
        run(subprocess.list2cmdline([str(archive)])+" /S /D="+str(ocrdir),log)
    for language in ("rus","eng"):
        dest=ocrdir/"tessdata"/(language+".traineddata")
        download("https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/"+language+".traineddata",dest,log,progress)
    ocr_env=env.copy();ocr_env["TESSDATA_PREFIX"]=str(ocrdir/"tessdata")
    run([ocr,"--list-langs"],log,ocr_env)
    langs=subprocess.check_output([str(ocr),"--list-langs"],env=ocr_env,text=True,creationflags=CREATE_NO_WINDOW)
    if not {"rus","eng"}.issubset(set(langs.splitlines())):raise RuntimeError("Russian/English OCR data missing")
    run([python,"-c","import open_webui,torch; print('Open WebUI / torch OK')"],log)
    stage(3,"Qwen / Qwen3Guard")
    model="qwen-"+profile+".gguf"
    if not smoke:download("https://huggingface.co/unsloth/Qwen3.5-"+profile+"-GGUF/resolve/main/Qwen3.5-"+profile+"-Q4_K_M.gguf",private/model,log,progress,minimum=1000000000 if profile=="2B" else 2500000000,update=update_models)
    if not smoke:download("https://huggingface.co/QuantFactory/Qwen3Guard-Gen-0.6B-GGUF/resolve/main/Qwen3Guard-Gen-0.6B.Q4_K_M.gguf",private/"guard.gguf",log,progress,minimum=400000000,update=update_models)
    if not smoke and image_mode!="ocr" and (binaries/"llama-mtmd-cli.exe").exists():
        name="mmproj-"+profile+".gguf"
        download(registry.component(name)["source"],private/name,log,progress,minimum=600000000,update=update_models)
    (root/"model-name").write_text(model,encoding="utf-8")
    (root/"language").write_text(lang,encoding="utf-8")
    stage(4,"PDF / local account")
    env.update(HF_HOME=str(data/"hf"),HOME=str(data),HF_HUB_DISABLE_TELEMETRY="1")
    run([python,root/"embedding_model.py"],log,env)
    if subprocess.run([str(python),"-c","import faster_whisper"],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=CREATE_NO_WINDOW).returncode:
        run([uvexe,"pip","install","--python",python,"faster-whisper>=1.2,<2"],log,env)
    speech="base" if smoke else speech_size()
    run([python,root/"speech_model.py",data/("whisper-"+speech),"--install"],log,env)
    (root/"speech-profile").write_text(speech,encoding="ascii")
    bootstrap=data/"bootstrap.json"
    if not (data/"webui.db").exists() or smoke:
        bootstrap.write_text(json.dumps({"WEBUI_ADMIN_EMAIL":email,"WEBUI_ADMIN_PASSWORD":password}),encoding="utf-8")
    stage(5,"Local services")
    register(root,python,log)
    try:
        wait("http://127.0.0.1:8765/health")
        wait(URL+"health")
        if not existing_account:
            account=request(URL+"api/v1/auths/signin",json.dumps({"email":email,"password":password}).encode(),timeout=20)
            if account.get("role")!="admin":raise RuntimeError("Parent login verification failed")
        if bootstrap.exists() and not existing_account:
            bootstrap.unlink()
            session_stop()
            session_start()
        wait(URL+"health")
        if not existing_account:
            account=request(URL+"api/v1/auths/signin",json.dumps({"email":email,"password":password}).encode(),timeout=20)
            if account.get("role")!="admin":raise RuntimeError("Parent login verification after restart failed")
    except Exception:
        # Keep the protected bootstrap file if the initial login never succeeded.
        # Report diagnostics before stopping tasks; do not overwrite failure logs.
        ps("Get-ScheduledTask -TaskName 'StudyTutor-*' | Select-Object TaskName,State; Get-ScheduledTask -TaskName 'StudyTutor-*' | Get-ScheduledTaskInfo | Select-Object TaskName,LastTaskResult,LastRunTime",log,allow=True)
        for file in sorted(data.glob("*.log")):
            log("--- "+file.name+" ---")
            try:
                for line in file.read_text(encoding="utf-8",errors="replace").splitlines()[-100:]:
                    log(line.replace(password,"[redacted]") if password else line)
            except OSError as exc:log(str(exc))
        stop(log)
        raise
    if smoke:
        registry=request("http://127.0.0.1:8765/v1/models")
        if not any(item.get("id")=="studytutor" for item in registry.get("data",[])):raise RuntimeError("Gateway model missing")
        session_stop()
        assert session_command("status")=="stopped"
        session_start()
        assert session_command("status")=="running"
        session_stop()
        for name in TASKS:ps("Unregister-ScheduledTask -TaskName "+quote(name)+" -Confirm:$false",log,allow=True)
        log("Native Windows service, admin login, on-demand start/stop smoke test passed (no LLM weights).")
        return
    (root/"installed").write_text("0.8.12",encoding="ascii")
    for filename in (model,"guard.gguf","mmproj-"+profile+".gguf"):
        (private/(filename+".previous")).unlink(missing_ok=True)
    for filename in ("uv.zip","llama.zip","tesseract.exe"):
        (cache/filename).unlink(missing_ok=True)
    # Public shortcut runs the unprivileged native chat window, never setup.
    desktop=Path(os.environ.get("PUBLIC",r"C:\Users\Public"))/"Desktop"
    if getattr(sys,"frozen",False):
        installed_app=root/"StudyTutor.exe"
        if Path(sys.executable).resolve()!=installed_app.resolve():shutil.copy2(sys.executable,installed_app)
        if desktop.is_dir():
            ps("$ErrorActionPreference='Stop'; $s=New-Object -ComObject WScript.Shell; $l=$s.CreateShortcut("+quote(desktop/"StudyTutor.lnk")+"); $l.TargetPath="+quote(installed_app)+"; $l.Arguments='--chat'; $l.WorkingDirectory="+quote(root)+"; $l.Save()",log)
            (desktop/"StudyTutor.url").unlink(missing_ok=True)
    session_stop()
    for chosen,name,package,link in [(extras[0],"Thonny","AivarAnnamaa.Thonny","https://thonny.org/"),(extras[1],"VS Code","Microsoft.VisualStudioCode","https://code.visualstudio.com/")]:
        if not chosen:continue
        winget=shutil.which("winget")
        if winget and run([winget,"install","--id",package,"--exact","--source","winget","--scope","machine","--silent","--accept-package-agreements","--accept-source-agreements","--disable-interactivity"],log,allow=True)==0:
            log(name+" installed");continue
        log(name+": "+link)
        import webbrowser;webbrowser.open(link)
    stage(6,"Ready")
