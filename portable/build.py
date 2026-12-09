"""Package the native Windows wizard. No container resources are bundled."""
import os, platform, subprocess, sys
from pathlib import Path
if platform.system()!="Windows":
    raise SystemExit("Windows x64 only; use macos/build.sh on Apple Silicon")
ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
args=[sys.executable,"-m","PyInstaller","--noconfirm","--clean","--windowed","--onefile","--name","StudyTutor","--paths","portable","--collect-all","webview","--collect-all","pythonnet","--collect-all","clr_loader","--collect-all","pystray"]
for source in ("tutor.py","gateway.py","school_answers.py","webui_start.py","windows_service.py","components.json","embedding_model.py","speech_model.py","neural_ocr.py","image_analysis.py","component_registry.py","download_model.py"):
    args+=["--add-data",source+":."]
args+=["--paths",".","portable/launcher.py"]
subprocess.run(args,check=True)
