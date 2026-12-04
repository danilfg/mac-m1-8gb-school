"""Run one native Windows component as the restricted LocalService task."""
import os, subprocess, sys
from pathlib import Path
base=Path(__file__).resolve().parent
data=base/"webui-data"
private=base/"private"
mode=sys.argv[1]
if mode not in ("gateway.py","webui_start.py"):raise SystemExit(2)
os.environ.update(TUTOR_PRIVATE=str(private),TUTOR_BIN=str(base/"llama"),TUTOR_OCR=str(base/"ocr"/"tesseract.exe"),TESSDATA_PREFIX=str(base/"ocr"/"tessdata"),TUTOR_GPU="0",TUTOR_BIND="127.0.0.1",TUTOR_MODEL_FILE=(base/"model-name").read_text().strip(),TUTOR_LANG=(base/"language").read_text().strip(),HOME=str(data),HF_HOME=str(data/"hf"),TEMP=str(private),TMP=str(private),PYTHONDONTWRITEBYTECODE="1")
with (data/(mode+".log")).open("w",encoding="utf-8") as log:
    raise SystemExit(subprocess.call([sys.executable,"-u",str(base/mode)],cwd=base,stdout=log,stderr=subprocess.STDOUT))
