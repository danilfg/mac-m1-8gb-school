"""Unprivileged WebView2 desktop and tray for the fixed StudyTutor tasks."""
import os
import sys
import time
import threading
import subprocess
import winreg
from pathlib import Path
import windows_native as native

RUN_KEY=r"Software\Microsoft\Windows\CurrentVersion\Run"
PREF_KEY=r"Software\StudyTutor"

def pref(name,default=0):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,PREF_KEY) as k:return int(winreg.QueryValueEx(k,name)[0])
    except OSError:return default

def save(name,value):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,PREF_KEY) as k:winreg.SetValueEx(k,name,0,winreg.REG_DWORD,int(value))

def autostart():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,RUN_KEY) as k:return bool(winreg.QueryValueEx(k,"StudyTutor")[0])
    except OSError:return False

def toggle_autostart():
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,RUN_KEY) as k:
        if autostart():winreg.DeleteValue(k,"StudyTutor")
        else:winreg.SetValueEx(k,"StudyTutor",0,winreg.REG_SZ,subprocess.list2cmdline([str(native.ROOT/"StudyTutor.exe"),"--chat"]))

def dialog(message):
    import ctypes
    ctypes.windll.user32.MessageBoxW(None,str(message),"StudyTutor",0x10)

def open_desktop():
    import webview
    import pystray
    from PIL import Image,ImageDraw
    try:lang=(native.ROOT/"language").read_text().strip()
    except OSError:lang="ru"
    def t(ru,en):return en if lang=="en" else ru
    storage=Path(os.environ["LOCALAPPDATA"])/"StudyTutor"/"WebView"
    storage.mkdir(parents=True,exist_ok=True)
    # No JS bridge to native methods, and no external browser fallback.
    try:version=(native.ROOT/"installed").read_text().strip()
    except OSError:version="—"
    window=webview.create_window("StudyTutor "+version,html="<html><body style='font:18px sans-serif;padding:32px'>StudyTutor: starting…</body></html>",width=1100,height=760,min_size=(680,480))
    lock=threading.Lock()
    state={"status":"starting","hidden":None,"quit":False,"allow_close":False}
    finished=threading.Event()
    def task(action):
        if not lock.acquire(False):return
        def worker():
            try:action()
            except Exception as exc:
                state["status"]="error";state["quit"]=False
                dialog(t("Ошибка управления службами: ","Service control error: ")+str(exc))
            finally:
                lock.release()
                try:tray.update_menu()
                except Exception:pass
        threading.Thread(target=worker,daemon=True).start()
    def start():
        state["status"]="starting";native.session_start()
        state["status"]="running";window.load_url(native.URL)
    def stop(quit=False):
        state["status"]="stopping";native.session_stop()
        state["status"]="stopped";window.load_html("<html><body>StudyTutor: stopped</body></html>")
        if quit:
            state["allow_close"]=True;window.destroy()
    def show(*_):
        state["hidden"]=None;window.show()
        if state["status"]!="running":task(start)
    def quit_app(*_):
        if state["quit"]:return
        state["quit"]=True
        if lock.locked():state["quit"]=False;dialog(t("Дождитесь завершения запуска или остановки.","Wait for the current start/stop operation."));return
        task(lambda:stop(True))
    def restart(*_):
        def work():stop();start()
        task(work)
    def on_close():
        if state["allow_close"]:return True
        if pref("Background"):
            state["hidden"]=time.monotonic();window.hide()
        else:quit_app()
        return False
    def update(*_):
        def work():
            stop()
            exe=native.ROOT/"StudyTutor.exe"
            subprocess.Popen([str(exe),"--setup"])
            state["allow_close"]=True;window.destroy()
        task(work)
    def set_bg(*_):save("Background",not pref("Background"));tray.update_menu()
    def set_idle(*_):save("IdleStop",not pref("IdleStop"));tray.update_menu()
    def set_auto(*_):
        try:toggle_autostart();tray.update_menu()
        except OSError as exc:dialog(exc)
    def minutes(n):
        def callback(*_):save("IdleMinutes",n);tray.update_menu()
        return callback
    def usage():
        import ctypes
        class Memory(ctypes.Structure):
            _fields_=[("length",ctypes.c_ulong),("load",ctypes.c_ulong)]+[(n,ctypes.c_ulonglong) for n in ("total","available","page_total","page_available","virtual_total","virtual_available","extended")]
        m=Memory();m.length=ctypes.sizeof(m)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):return f"{(m.total-m.available)//1048576} / {m.total//1048576} MiB"
        return "—"
    def diagnostics(*_):dialog("StudyTutor "+version+"\n"+t("Состояние: ","State: ")+state["status"]+"\n"+t("Оперативная память системы: ","System RAM: ")+usage())
    def about(*_):
        try:
            info=native.request("http://127.0.0.1:8765/health",timeout=2)
        except Exception:info={}
        dialog("StudyTutor "+version+"\nGateway: "+str(info.get("gateway_version","—"))+"\nLLM: "+str(info.get("main_model","—"))+"\nWhisper: "+str(info.get("speech_model","—"))+"\n"+t("RAM системы: ","System RAM: ")+usage())
    def cancel(*_):
        try:native.request("http://127.0.0.1:8765/cancel",b"{}",timeout=5)
        except Exception as exc:dialog(exc)
    def monitor():
        while not finished.wait(5):
            if state["status"]=="running" and state["hidden"] and pref("IdleStop") and time.monotonic()-state["hidden"]>=60*pref("IdleMinutes",10):
                try:
                    if native.request("http://127.0.0.1:8765/health",timeout=2).get("busy") is False:task(stop)
                except Exception:pass
            try:tray.update_menu()
            except Exception:pass
    image=Image.new("RGBA",(64,64),(30,99,201,255))
    d=ImageDraw.Draw(image);d.polygon([(6,22),(32,9),(58,22),(32,35)],fill="white");d.rectangle((17,30,47,45),fill="white")
    M=pystray.MenuItem
    def state_text(_):return "StudyTutor "+version+" — "+state["status"]
    def memory_text(_):return t("RAM системы: ","System RAM: ")+usage()
    idle_menu=pystray.Menu(*(M(str(n)+t(" мин"," min"),minutes(n),checked=lambda _,n=n:pref("IdleMinutes",10)==n,radio=True) for n in (1,5,10,15,30)))
    tray=pystray.Icon("StudyTutor",image,"StudyTutor",menu=pystray.Menu(
        M(state_text,None,enabled=False),M(memory_text,None,enabled=False),
        M(t("Открыть чат","Open chat"),show,default=True),
        M(t("О программе","About StudyTutor"),about),
        M(t("Остановить генерацию","Stop generation"),cancel),
        M(t("Перезапустить службы","Restart services"),restart),
        M(t("Работать в фоне","Keep running in background"),set_bg,checked=lambda _:bool(pref("Background"))),
        M(t("Остановить после бездействия (фон)","Stop after inactivity (background)"),set_idle,checked=lambda _:bool(pref("IdleStop"))),
        M(t("Интервал","Interval"),idle_menu),
        M(t("Запуск при входе в Windows","Start at Windows sign-in"),set_auto,checked=lambda _:autostart()),
        M(t("Обновить / восстановить","Update / repair"),update),
        M(t("Диагностика","Diagnostics"),diagnostics),
        M(t("Полностью завершить","Quit completely"),quit_app)))
    window.events.closing += on_close
    def init():
        tray.run_detached()
        threading.Thread(target=monitor,daemon=True).start()
        task(start)
    try:
        webview.start(init,gui="edgechromium",private_mode=False,storage_path=str(storage))
    finally:
        finished.set()
        try:tray.stop()
        except Exception:pass
        if state["status"]!="stopped":
            try:native.session_stop()
            except Exception as exc:dialog(exc)
