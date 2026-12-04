"""Cross-platform StudyTutor installer/launcher. Docker access is for parents only."""
import os
import platform
import queue
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk, messagebox
import urllib.request
import webbrowser

BASE=Path(getattr(sys,"_MEIPASS",Path(__file__).resolve().parents[1]))
COMPOSE=BASE/"portable"/"compose.yml"
DOCKER_URL="https://docs.docker.com/get-docker/"
URL="http://127.0.0.1:8080/"
IS_WIN=platform.system()=="Windows"
IS_MAC=platform.system()=="Darwin"

def healthy():
    try:
        with urllib.request.urlopen(URL+"health",timeout=1) as r: return r.status==200
    except Exception: return False

def run_cmd(args,env=None):
    return subprocess.run(args,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace",timeout=15,check=False)

def disk_gib():
    return shutil.disk_usage(Path.home()).free//(1024**3)

def ram_gib():
    try:
        if IS_WIN:
            import ctypes
            class Status(ctypes.Structure):
                _fields_=[("length",ctypes.c_ulong),("load",ctypes.c_ulong)]+[(k,ctypes.c_ulonglong) for k in ("total","available","page_total","page_available","virtual_total","virtual_available","extended")]
            status=Status();status.length=ctypes.sizeof(status)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return round(status.total/1073741824)
        elif IS_MAC:
            return round(int(subprocess.check_output(["/usr/sbin/sysctl","-n","hw.memsize"],text=True))/1073741824)
        else:
            return round(os.sysconf("SC_PHYS_PAGES")*os.sysconf("SC_PAGE_SIZE")/1073741824)
    except Exception:pass
    return None

def compose_args(*args):
    return ["docker","compose","-f",str(COMPOSE),*args]

class Wizard:
    def __init__(self,root):
        self.root=root
        self.lang=tk.StringVar(value="Русский")
        self.memory=ram_gib()
        self.profile=tk.StringVar(value="4B" if self.memory and self.memory>=16 else "2B")
        self.thonny=tk.BooleanVar(value=True)
        self.vscode=tk.BooleanVar(value=False)
        self.email=tk.StringVar()
        self.password=tk.StringVar()
        self.events=queue.Queue()
        self.busy=False
        root.title("StudyTutor 0.5")
        root.geometry("770x790")
        root.minsize(690,740)
        root.columnconfigure(0,weight=1);root.rowconfigure(0,weight=1)
        self.frame=ttk.Frame(root,padding=24)
        self.frame.grid(sticky="nsew")
        self.frame.columnconfigure(1,weight=1)
        self.frame.rowconfigure(10,weight=1)
        self.heading=ttk.Label(self.frame,font=("TkDefaultFont",22,"bold"));self.heading.grid(row=0,column=0,columnspan=2,sticky="w")
        self.subtitle=ttk.Label(self.frame,wraplength=680);self.subtitle.grid(row=1,column=0,columnspan=2,sticky="w",pady=(4,16))
        self.language_label=ttk.Label(self.frame);self.language_label.grid(row=2,column=0,sticky="w",pady=4)
        self.language_menu=ttk.Combobox(self.frame,textvariable=self.lang,values=("Русский","English"),state="readonly",width=22)
        self.language_menu.grid(row=2,column=1,sticky="w");self.language_menu.bind("<<ComboboxSelected>>",lambda _:self.refresh())
        self.model_label=ttk.Label(self.frame);self.model_label.grid(row=3,column=0,sticky="w")
        model_box=ttk.Frame(self.frame);model_box.grid(row=3,column=1,sticky="w")
        self.models=[]
        for value in ("2B","4B"):
            btn=ttk.Radiobutton(model_box,text=value,variable=self.profile,value=value,command=self.refresh);btn.pack(side="left",padx=(0,12));self.models.append(btn)
        self.mandatory=ttk.Label(self.frame,wraplength=680);self.mandatory.grid(row=4,column=0,columnspan=2,sticky="w",pady=10)
        extras=ttk.Frame(self.frame);extras.grid(row=5,column=0,columnspan=2,sticky="w")
        self.thonny_box=ttk.Checkbutton(extras,variable=self.thonny,command=self.refresh);self.thonny_box.pack(side="left",padx=(0,16))
        self.vscode_box=ttk.Checkbutton(extras,variable=self.vscode,command=self.refresh);self.vscode_box.pack(side="left")
        self.email_label=ttk.Label(self.frame);self.email_label.grid(row=6,column=0,sticky="w",pady=(14,4))
        self.email_entry=ttk.Entry(self.frame,textvariable=self.email);self.email_entry.grid(row=6,column=1,sticky="ew",pady=(14,4))
        self.password_label=ttk.Label(self.frame);self.password_label.grid(row=7,column=0,sticky="w",pady=4)
        self.password_entry=ttk.Entry(self.frame,textvariable=self.password,show="•");self.password_entry.grid(row=7,column=1,sticky="ew")
        self.space=ttk.Label(self.frame,font=("TkDefaultFont",13,"bold"));self.space.grid(row=8,column=0,columnspan=2,sticky="w",pady=12)
        self.notice=ttk.Label(self.frame,wraplength=680);self.notice.grid(row=9,column=0,columnspan=2,sticky="w",pady=(0,10))
        self.log=tk.Text(self.frame,height=11,wrap="word",state="disabled");self.log.grid(row=10,column=0,columnspan=2,sticky="nsew")
        row=ttk.Frame(self.frame);row.grid(row=11,column=0,columnspan=2,sticky="ew",pady=(14,0))
        self.docker_btn=ttk.Button(row,command=lambda:webbrowser.open(DOCKER_URL));self.docker_btn.pack(side="left")
        self.open_btn=ttk.Button(row,command=self.open_chat);self.open_btn.pack(side="right",padx=(8,0))
        self.install_btn=ttk.Button(row,command=self.install);self.install_btn.pack(side="right")
        self.root.protocol("WM_DELETE_WINDOW",self.close)
        self.refresh();root.after(100,self.poll)

    def t(self,ru,en): return en if self.lang.get()=="English" else ru
    def need(self): return (30 if self.profile.get()=="2B" else 32)+(1 if self.vscode.get() else 0)
    def refresh(self):
        self.heading.configure(text=self.t("Установка ИИ-репетитора","Install StudyTutor"))
        hardware=platform.system()+" "+platform.machine()+" • "+str(self.memory or "?")+" GiB RAM • CPU"
        self.subtitle.configure(text=self.t("Open WebUI • локальная учёба и программирование • "+hardware,"Open WebUI • local learning and coding • "+hardware))
        self.language_label.configure(text=self.t("Язык","Language"))
        self.model_label.configure(text=self.t("Модель","Model"))
        self.models[0].configure(text=self.t("2B (~1,3 ГБ)","2B (~1.3 GB)"))
        self.models[1].configure(text=self.t("4B (~2,8 ГБ)","4B (~2.8 GB)"))
        self.mandatory.configure(text=self.t("Обязательно: Docker, Open WebUI, llama.cpp (CPU), Qwen3Guard, OCR, PDF.","Required: Docker, Open WebUI, llama.cpp (CPU), Qwen3Guard, OCR, PDF."))
        self.thonny_box.configure(text=self.t("Thonny (ссылка на установку)","Thonny (installer link)"))
        self.vscode_box.configure(text=self.t("VS Code (ссылка на установку)","VS Code (installer link)"))
        self.email_label.configure(text=self.t("Email родителя","Parent email"))
        self.password_label.configure(text=self.t("Пароль (12+ символов)","Password (12+ characters)"))
        self.space.configure(text=self.t(f"Свободно: {disk_gib()} ГиБ / рекомендуется: {self.need()} ГиБ",f"Free: {disk_gib()} GiB / recommended: {self.need()} GiB"))
        self.notice.configure(text=self.t("Установите и запустите Docker заранее. 16 ГБ RAM рекомендуется; 8 ГБ — экспериментально. Пароль локального администратора не записывается в лог. Docker-доступ только у родителя.","Install and start Docker first. 16 GB RAM recommended; 8 GB experimental. Local admin password is not logged. Docker access is for parents only."))
        self.docker_btn.configure(text=self.t("Скачать Docker","Get Docker"))
        self.open_btn.configure(text=self.t("Открыть чат","Open chat"))
        self.install_btn.configure(text=self.t("Установить / обновить","Install / update"))

    def close(self):
        if self.busy:
            messagebox.showwarning("StudyTutor",self.t("Установка ещё выполняется. Дождитесь завершения.","Installation is running. Please let it finish."))
        else:self.root.destroy()

    def open_chat(self):
        if healthy():webbrowser.open(URL)
        else:messagebox.showwarning("StudyTutor",self.t("Службы недоступны. Родителю нужно запустить Docker и установщик.","Services unavailable. Parent must start Docker and the installer."))

    def append(self,line):
        self.log.configure(state="normal");self.log.insert("end",line+"\n");self.log.see("end");self.log.configure(state="disabled")

    def poll(self):
        try:
            while True:
                kind,value=self.events.get_nowait()
                if kind=="log":self.append(value)
                elif kind=="done":
                    self.busy=False;self.install_btn.configure(state="normal")
                    if value:webbrowser.open(URL)
        except queue.Empty:pass
        self.root.after(100,self.poll)

    def install(self):
        if self.busy:return
        if not shutil.which("docker"):
            messagebox.showerror("StudyTutor",self.t("Docker не найден. Установите Docker Desktop / Engine, запустите и повторите.","Docker not found. Install and start Docker Desktop / Engine, then retry."));return
        if disk_gib()<self.need():
            messagebox.showerror("StudyTutor",self.t("Недостаточно места.","Not enough free disk space."));return
        email=self.email.get().strip(); password=self.password.get()
        if "@" not in email or len(password)<12:
            messagebox.showerror("StudyTutor",self.t("Введите email и пароль от 12 символов для локального входа.","Enter a local login email and a password of at least 12 characters."));return
        lang="en" if self.lang.get()=="English" else "ru"
        profile=self.profile.get();extras=(self.thonny.get(),self.vscode.get())
        self.password.set("");self.busy=True;self.install_btn.configure(state="disabled")
        threading.Thread(target=self.worker,args=(lang,profile,email,password,extras),daemon=True).start()

    def worker(self,lang,profile,email,password,extras):
        def log(s):self.events.put(("log",s))
        def tr(ru,en):return en if lang=="en" else ru
        env=os.environ.copy()
        env.update(TUTOR_PROFILE=profile,TUTOR_LANG=lang,TUTOR_LOCALE="en-US" if lang=="en" else "ru-RU",WEBUI_ADMIN_EMAIL=email,WEBUI_ADMIN_PASSWORD=password,DOCKER_CLI_HINTS="false")
        def command(args):
            log("$ "+" ".join(args))
            proc=subprocess.Popen(args,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace")
            for line in proc.stdout:
                log(line.rstrip().replace(password,"[redacted]") if password else line.rstrip())
            if proc.wait()!=0:raise RuntimeError("Command failed: "+args[0])
        ok=False
        try:
            command(["docker","info","--format","{{.ServerVersion}}"])
            command(["docker","compose","version"])
            command(compose_args("build","gateway"))
            command(compose_args("pull","webui"))
            # Stop both containers before switching the selected model symlink.
            command(compose_args("stop"))
            command(compose_args("run","--rm","--no-deps","gateway","download"))
            command(compose_args("up","-d","--wait","--wait-timeout","600"))
            import time
            for _ in range(120):
                if healthy():break
                time.sleep(2)
            else:raise RuntimeError("Open WebUI did not respond")
            # Verify bootstrap credentials and clear them from Docker container configuration.
            import json
            payload=json.dumps({"email":email,"password":password}).encode("utf-8")
            req=urllib.request.Request(URL+"api/v1/auths/signin",data=payload,headers={"Content-Type":"application/json"})
            try:
                with urllib.request.urlopen(req,timeout=20) as response:
                    account=json.load(response)
                if account.get("role")!="admin":raise RuntimeError("Parent account is not an administrator")
            finally:
                env["WEBUI_ADMIN_EMAIL"]="";env["WEBUI_ADMIN_PASSWORD"]=""
                command(compose_args("up","-d","--no-deps","--force-recreate","webui"))
            for _ in range(120):
                if healthy():break
                time.sleep(2)
            else:raise RuntimeError("Open WebUI did not restart")
            log(tr("Службы запущены. Проверьте вход родителя и настройки доступа.","Services ready. Verify parent login and access settings."))
            for selected,name,link in [(extras[0],"Thonny","https://thonny.org/"),(extras[1],"VS Code","https://code.visualstudio.com/")]:
                if selected:
                    # IDE install is deliberately not elevated from this GUI; link to official installer.
                    log(tr("Дополнительная IDE, установите отдельно: ","Optional IDE, install separately: ")+name+" "+link)
            ok=True
        except Exception as exc:log(tr("Ошибка: ","Error: ")+str(exc).replace(password,"[redacted]"))
        finally:self.events.put(("done",ok))

if __name__=="__main__":
    if "--self-test" in sys.argv:
        for path in (COMPOSE, BASE/"portable"/"Dockerfile", BASE/"portable"/"download_models.py", BASE/"tutor.py", BASE/"gateway.py", BASE/".dockerignore"):
            if not path.is_file(): raise SystemExit("Missing resource: "+str(path))
        sys.exit(0)
    if "--setup" not in sys.argv and healthy():
        webbrowser.open(URL);sys.exit(0)
    root=tk.Tk();wizard=Wizard(root)
    if "--screenshots" in sys.argv:
        from PIL import ImageGrab
        target=Path(sys.argv[sys.argv.index("--screenshots")+1]);target.mkdir(parents=True,exist_ok=True)
        def capture():
            root.update_idletasks()
            def snap(name):
                root.update()
                x,y=root.winfo_rootx(),root.winfo_rooty()
                ImageGrab.grab(bbox=(x,y,x+root.winfo_width(),y+root.winfo_height())).save(target/name)
            snap("01-portable-ru.png")
            wizard.lang.set("English");wizard.profile.set("4B");wizard.vscode.set(True);wizard.refresh()
            snap("02-portable-en.png")
            root.destroy()
        root.after(1000,capture)
    root.mainloop()
