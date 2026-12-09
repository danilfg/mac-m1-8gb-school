"""Native Windows StudyTutor installer/launcher."""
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
import tempfile
import release_update

BASE=Path(getattr(sys,"_MEIPASS",Path(__file__).resolve().parents[1]))
URL="http://127.0.0.1:8080/"
IS_WIN=platform.system()=="Windows"
IS_MAC=platform.system()=="Darwin"
if IS_WIN:
    import windows_native

def healthy():
    if IS_WIN:return windows_native.healthy()
    try:
        with urllib.request.urlopen(URL+"health",timeout=1) as r: return r.status==200
    except Exception: return False

def run_cmd(args,env=None):
    return subprocess.run(args,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace",timeout=15,check=False)

def disk_gib():
    return shutil.disk_usage(windows_native.ROOT.parent if IS_WIN else Path.home()).free//(1024**3)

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

def automatic_profile(memory):
    return "4B" if memory is not None and memory>=16 else "2B"

def effective_settings(memory, advanced, profile, image_mode, extras, defaults, update_models):
    if not advanced:
        return automatic_profile(memory),"hybrid",defaults,True
    return profile,image_mode,extras,update_models

class Wizard:
    def __init__(self,root):
        self.root=root
        self.lang=tk.StringVar(value="Русский")
        self.memory=ram_gib()
        self.existing=IS_WIN and (windows_native.ROOT/"installed").is_file()
        self.profile=tk.StringVar(value=automatic_profile(self.memory))
        self.image_mode=tk.StringVar(value="hybrid")
        if self.existing:
            try:
                saved=(windows_native.ROOT/"image-mode").read_text().strip()
                if saved in ("ocr","vision","hybrid"):self.image_mode.set(saved)
            except OSError:pass
        self.advanced=tk.BooleanVar(value=False)
        self.update_models=tk.BooleanVar(value=True)
        self.defaults=(not self.existing,False)
        self.thonny=tk.BooleanVar(value=self.defaults[0])
        self.vscode=tk.BooleanVar(value=self.defaults[1])
        self.email=tk.StringVar()
        self.password=tk.StringVar()
        self.events=queue.Queue()
        self.busy=False
        root.title("StudyTutor 0.8.12")
        root.geometry("800x850")
        root.minsize(690,790)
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
        model_box=ttk.Frame(self.frame);model_box.grid(row=3,column=1,sticky="w");self.model_box=model_box
        self.models=[]
        for value in ("2B","4B"):
            btn=ttk.Radiobutton(model_box,text=value,variable=self.profile,value=value,command=self.refresh);btn.pack(side="left",padx=(0,12));self.models.append(btn)
        photo=ttk.Frame(self.frame);photo.grid(row=4,column=0,columnspan=2,sticky="ew",pady=4);self.photo=photo
        self.mandatory=ttk.Label(photo,wraplength=680);self.mandatory.pack(anchor="w")
        choices=ttk.Frame(photo);choices.pack(anchor="w",pady=3)
        self.photo_label=ttk.Label(choices);self.photo_label.pack(side="left",padx=(0,12))
        self.photo_choices=[]
        for mode in ("ocr","vision","hybrid"):
            choice=ttk.Radiobutton(choices,variable=self.image_mode,value=mode,command=self.refresh);choice.pack(side="left",padx=(0,10));self.photo_choices.append(choice)
        extras=ttk.Frame(self.frame);extras.grid(row=5,column=0,columnspan=2,sticky="w");self.extras=extras
        self.thonny_box=ttk.Checkbutton(extras,variable=self.thonny,command=self.refresh);self.thonny_box.pack(side="left",padx=(0,16))
        self.vscode_box=ttk.Checkbutton(extras,variable=self.vscode,command=self.refresh);self.vscode_box.pack(side="left")
        self.auto_summary=ttk.Label(self.frame,wraplength=680,justify="left");self.auto_summary.grid(row=3,column=0,columnspan=2,sticky="w",pady=12)
        self.models_update_box=ttk.Checkbutton(model_box,variable=self.update_models,command=self.refresh)
        self.email_label=ttk.Label(self.frame);self.email_label.grid(row=6,column=0,sticky="w",pady=(14,4))
        self.email_entry=ttk.Entry(self.frame,textvariable=self.email);self.email_entry.grid(row=6,column=1,sticky="ew",pady=(14,4))
        self.password_label=ttk.Label(self.frame);self.password_label.grid(row=7,column=0,sticky="w",pady=4)
        self.password_entry=ttk.Entry(self.frame,textvariable=self.password,show="•");self.password_entry.grid(row=7,column=1,sticky="ew")
        self.space=ttk.Label(self.frame,font=("TkDefaultFont",13,"bold"));self.space.grid(row=8,column=0,columnspan=2,sticky="w",pady=4)
        self.warning=ttk.Label(self.frame,wraplength=730,foreground="#a34b00");self.warning.grid(row=12,column=0,columnspan=2,sticky="w",pady=5)
        self.progress_label=ttk.Label(self.frame,wraplength=730);self.progress_label.grid(row=13,column=0,columnspan=2,sticky="w")
        self.progress=ttk.Progressbar(self.frame,mode="determinate",maximum=100);self.progress.grid(row=14,column=0,columnspan=2,sticky="ew",pady=4)
        self.notice=ttk.Label(self.frame,wraplength=680);self.notice.grid(row=9,column=0,columnspan=2,sticky="w",pady=(0,10))
        self.log=tk.Text(self.frame,height=11,wrap="word",state="disabled");self.log.grid(row=10,column=0,columnspan=2,sticky="nsew")
        row=ttk.Frame(self.frame);row.grid(row=11,column=0,columnspan=2,sticky="ew",pady=(14,0))
        self.advanced_box=ttk.Checkbutton(row,variable=self.advanced,command=self.refresh);self.advanced_box.pack(side="left")
        self.open_btn=ttk.Button(row,command=self.open_chat);self.open_btn.pack(side="right",padx=(8,0))
        self.install_btn=ttk.Button(row,command=self.install);self.install_btn.pack(side="right")
        self.root.protocol("WM_DELETE_WINDOW",self.close)
        self.refresh();root.after(100,self.poll)

    def t(self,ru,en): return en if self.lang.get()=="English" else ru
    def settings(self):
        return effective_settings(self.memory,self.advanced.get(),self.profile.get(),self.image_mode.get(),(self.thonny.get(),self.vscode.get()),self.defaults,self.update_models.get())
    def need(self):
        profile,image,extras,updates=self.settings()
        return windows_native.required_space(profile,extras,update_models=updates,image_mode=image)
    def refresh(self):
        self.heading.configure(text=self.t("Установка ИИ-репетитора","Install StudyTutor"))
        hardware=platform.system()+" "+platform.machine()+" • "+str(self.memory or "?")+" GiB RAM • CPU"
        self.subtitle.configure(text=self.t("Open WebUI • локальная учёба и программирование • "+hardware,"Open WebUI • local learning and coding • "+hardware))
        self.language_label.configure(text=self.t("Язык","Language"))
        self.model_label.configure(text=self.t("Модель","Model"))
        self.photo_label.configure(text=self.t("Анализ фото","Photo analysis"))
        for choice,label in zip(self.photo_choices,[self.t("Экономичный OCR","Lightweight OCR"),"Qwen Vision",self.t("OCR + Vision","OCR + Vision")]):choice.configure(text=label)
        self.models[0].configure(text=self.t("2B (~1,3 ГБ)","2B (~1.3 GB)"))
        self.models[1].configure(text=self.t("4B (~2,8 ГБ; RAM 16 ГБ)","4B (~2.8 GB; 16 GB RAM)"))
        low=self.settings()[0]=="4B" and (self.memory is None or self.memory<16)
        self.warning.configure(text=self.t("Для Qwen3.5 4B рекомендуется 16 ГБ RAM. На 8 ГБ возможны зависания, медленные ответы и подкачка. Лучше выбрать 2B.","Qwen3.5 4B recommends 16 GB RAM. With 8 GB it may be slow or freeze. Choose 2B for better stability.") if low else "")
        self.mandatory.configure(text=self.t("Автоматически: Python, Open WebUI, llama.cpp (CPU), Qwen3Guard, нейросетевое OCR, Qwen Vision, PDF. Docker не нужен.","Automatic: Python, Open WebUI, llama.cpp (CPU), Qwen3Guard, neural OCR, Qwen Vision, PDF. No Docker required."))
        self.thonny_box.configure(text=self.t("Thonny — изучение Python","Thonny — learn Python"))
        self.vscode_box.configure(text="VS Code")
        self.advanced_box.configure(text=self.t("Расширенная настройка установки","Advanced installation settings"))
        self.models_update_box.configure(text=self.t("Обновлять модели","Update models"))
        self.auto_summary.configure(text=self.t(f"Автоматически подобрано: Qwen3.5 {automatic_profile(self.memory)}\nФото, PDF, голосовой ввод и безопасный чат включены.",f"Automatically selected: Qwen3.5 {automatic_profile(self.memory)}\nPhoto analysis, PDFs, voice input and moderated chat included."))
        for control in (self.model_label,self.model_box,self.photo,self.extras):
            if self.advanced.get():control.grid()
            else:control.grid_remove()
        if self.advanced.get():
            self.auto_summary.grid_remove()
            self.models_update_box.pack(side="left")
        else:
            self.auto_summary.grid()
            self.models_update_box.pack_forget()
        if self.existing:
            self.email_entry.configure(state="disabled");self.password_entry.configure(state="disabled")
            self.heading.configure(text=self.t("Обновление ИИ-репетитора","Update StudyTutor"))
        self.email_label.configure(text=self.t("Email родителя","Parent email"))
        self.password_label.configure(text=self.t("Пароль (12+ символов)","Password (12+ characters)"))
        self.space.configure(text=self.t(f"Свободно: {disk_gib()} ГиБ / рекомендуется: {self.need()} ГиБ",f"Free: {disk_gib()} GiB / recommended: {self.need()} GiB"))
        self.notice.configure(text=self.t("Обычный режим проверяет GitHub и обновляет совместимые компоненты. В расширенном можно сохранить модели. Для установки нужны права администратора Windows.","Standard mode checks GitHub and updates compatible components. Advanced mode can retain models. Windows administrator approval is required."))
        self.open_btn.configure(text=self.t("Открыть чат","Open chat"))
        self.install_btn.configure(text=self.t("Установить / обновить","Install / update"))

    def close(self):
        if self.busy:
            messagebox.showwarning("StudyTutor",self.t("Установка ещё выполняется. Дождитесь завершения.","Installation is running. Please let it finish."))
        else:self.root.destroy()

    def open_chat(self):
        if (windows_native.ROOT/"StudyTutor.exe").is_file():
            subprocess.Popen([str(windows_native.ROOT/"StudyTutor.exe"),"--chat"])
        else:messagebox.showwarning("StudyTutor",self.t("Сначала установите приложение.","Install the application first."))

    def append(self,line):
        self.log.configure(state="normal");self.log.insert("end",line+"\n");self.log.see("end");self.log.configure(state="disabled")

    def poll(self):
        try:
            while True:
                kind,value=self.events.get_nowait()
                if kind=="log":self.append(value)
                elif kind=="stage":
                    n,label=value;self.progress.stop();self.progress.configure(mode="determinate",value=min(100,(n-1)*20));self.progress_label.configure(text=f"{min(n,5)}/5 — {label}")
                elif kind=="download":
                    name,count,total=value
                    self.progress_label.configure(text=f"{name} — {count//1048576} MiB"+(f" / {total//1048576} MiB" if total else ""))
                    if total:self.progress.stop();self.progress.configure(mode="determinate",value=min(100,count*100/total))
                    else:self.progress.configure(mode="indeterminate");self.progress.start(15)
                elif kind=="handoff":
                    self.busy=False;self.root.destroy();return
                elif kind=="done":
                    self.progress.stop();self.progress.configure(mode="determinate",value=100 if value else 0)
                    self.progress_label.configure(text=self.t("Готово","Ready") if value else self.t("Установка остановлена. Повторите после проверки сообщения.","Installation stopped. Review the error and retry."))
                    self.busy=False;self.install_btn.configure(state="normal")
                    if value:messagebox.showinfo("StudyTutor",self.t("Установка завершена. Откройте StudyTutor с рабочего стола.","Installation complete. Open StudyTutor from the desktop."))
        except queue.Empty:pass
        self.root.after(100,self.poll)

    def install(self):
        if self.busy:return
        if IS_WIN and not windows_native.admin():
            if windows_native.elevate():self.root.destroy()
            else:messagebox.showwarning("StudyTutor",self.t("Нужно разрешить установку в окне Windows.","Approve installation in the Windows prompt."))
            return
        if disk_gib()<self.need():
            messagebox.showerror("StudyTutor",self.t("Недостаточно места.","Not enough free disk space."));return
        if self.settings()[0]=="4B" and (self.memory is None or self.memory<16):
            if not messagebox.askyesno("StudyTutor",self.t("Для 4B рекомендуется 16 ГБ RAM. На 8 ГБ лучше 2B. Всё равно установить 4B?","4B recommends 16 GB RAM. On 8 GB, 2B is preferable. Install 4B anyway?")):return
        email=self.email.get().strip(); password=self.password.get()
        if not self.existing and ("@" not in email or len(password)<12):
            messagebox.showerror("StudyTutor",self.t("Введите email и пароль от 12 символов для локального входа.","Enter a local login email and a password of at least 12 characters."));return
        lang="en" if self.lang.get()=="English" else "ru"
        profile,image_mode,extras,update_models=self.settings()
        self.password.set("");self.busy=True;self.install_btn.configure(state="disabled")
        threading.Thread(target=self.worker,args=(lang,profile,email,password,extras,update_models,not self.advanced.get(),image_mode),daemon=True).start()

    def worker(self,lang,profile,email,password,extras,update_models,check_release,image_mode):
        def log(s):self.events.put(("log",s.replace(password,"[redacted]") if password else s))
        ok=False
        try:
            if self.existing and check_release and "--from-update" not in sys.argv:
                work=Path(tempfile.mkdtemp(prefix="StudyTutor-update-"))
                try:
                    update=release_update.fetch_update("windows",work,report=log)
                except Exception as exc:
                    log("Release check failed: "+str(exc));shutil.rmtree(work,ignore_errors=True);update=None
                if update:
                    subprocess.Popen([str(update),"--setup","--from-update"])
                    self.events.put(("handoff",True));return
                shutil.rmtree(work,ignore_errors=True)
            windows_native.install(BASE,profile,lang,email,password,extras,log,lambda n,s:self.events.put(("stage",(n,s))),lambda name,n,total:self.events.put(("download",(name,n,total))),update_models=update_models,image_mode=image_mode)
            ok=True
        except Exception as exc:log(("Error: " if lang=="en" else "Ошибка: ")+str(exc))
        finally:self.events.put(("done",ok))

if __name__=="__main__":
    if not IS_WIN:
        raise SystemExit("This installer supports Windows x64 only. Use the native macOS app on Apple Silicon.")
    if "--self-test" in sys.argv:
        resources=(BASE/"tutor.py",BASE/"gateway.py",BASE/"school_answers.py",BASE/"webui_start.py",BASE/"windows_service.py",BASE/"speech_model.py")
        for path in resources:
            if not path.is_file(): raise SystemExit("Missing resource: "+str(path))
        import webview,pystray,windows_desktop
        sys.exit(0)
    # A normal user opens the native WebView2 window without elevation.
    if "--chat" in sys.argv:
        try:
            from windows_desktop import open_desktop
            open_desktop()
        except Exception as exc:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None,"StudyTutor: "+str(exc)+"\nWebView2 runtime is required.", "StudyTutor",0x10)
        sys.exit(0)
    if "--from-update" in sys.argv and getattr(sys,"frozen",False):
        source=Path(sys.executable)
        if source.parent.name.startswith("StudyTutor-update-") and source.name.startswith("StudyTutor-v"):
            import ctypes
            ctypes.windll.kernel32.MoveFileExW(str(source),None,4)
            ctypes.windll.kernel32.MoveFileExW(str(source.parent),None,4)
    root=tk.Tk()
    if IS_WIN and "--setup" not in sys.argv and "--screenshots" not in sys.argv and not windows_native.admin():
        root.withdraw()
        if windows_native.elevate():root.destroy();sys.exit(0)
        root.deiconify()
    wizard=Wizard(root)
    if "--from-update" in sys.argv and windows_native.admin():root.after(300,wizard.install)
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
            wizard.lang.set("English");wizard.memory=16;wizard.refresh()
            snap("02-portable-en.png")
            wizard.advanced.set(True);wizard.profile.set("4B");wizard.vscode.set(True);wizard.refresh()
            snap("04-portable-advanced-en.png")
            root.destroy()
        root.after(1000,capture)
    root.mainloop()
