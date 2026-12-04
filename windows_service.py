"""Run one native Windows component as the restricted LocalService task."""
import os, runpy, sys, traceback
from datetime import datetime, timezone
from pathlib import Path
base=Path(__file__).resolve().parent
data=base/"webui-data"
private=base/"private"
mode=sys.argv[1]
if mode not in ("gateway.py","webui_start.py"):raise SystemExit(2)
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
