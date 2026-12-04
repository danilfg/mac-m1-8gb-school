"""Package portable launcher on the current operating system."""
import os, platform, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
args=[sys.executable,"-m","PyInstaller","--noconfirm","--clean","--windowed","--name","StudyTutor"]
args+=["--onedir"] if platform.system()=="Darwin" else ["--onefile"]
resources=[("tutor.py","."),("gateway.py",".")]
if platform.system()!="Windows":resources += [("portable/compose.yml","portable"),("portable/Dockerfile","portable"),("portable/download_models.py","portable"),(".dockerignore",".")]
for source,target in resources:
    args+=["--add-data",source+":"+target]
if platform.system()=="Windows":
    for source in ("webui_start.py","windows_service.py"):
        args+=["--add-data",source+":."]
    args+=["--paths","portable"]
args+=["portable/launcher.py"]
subprocess.run(args,check=True)
