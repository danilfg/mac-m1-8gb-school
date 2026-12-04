"""Download selected local GGUF weights, verify header and length, then start gateway."""
import os, urllib.request, shutil, sys
from pathlib import Path
ROOT=Path("/models")
PROFILE=os.environ.get("TUTOR_PROFILE","2B")
if PROFILE not in ("2B","4B"):
    raise SystemExit("Invalid profile")
MODELS=[
    ("qwen-"+PROFILE+".gguf","https://huggingface.co/unsloth/Qwen3.5-"+PROFILE+"-GGUF/resolve/main/Qwen3.5-"+PROFILE+"-Q4_K_M.gguf",1000000000 if PROFILE=="2B" else 2500000000),
    ("guard.gguf","https://huggingface.co/QuantFactory/Qwen3Guard-Gen-0.6B-GGUF/resolve/main/Qwen3Guard-Gen-0.6B.Q4_K_M.gguf",400000000),
]
def valid(path,minimum):
    if not path.is_file() or path.stat().st_size<minimum: return False
    with path.open("rb") as f: return f.read(4)==b"GGUF"
def fetch(name,url,minimum):
    path=ROOT/name
    if valid(path,minimum): print("Cached:",name,flush=True);return
    temp=path.with_suffix(".part")
    req=urllib.request.Request(url,headers={"User-Agent":"StudyTutor/0.5"})
    with urllib.request.urlopen(req,timeout=60) as response,temp.open("wb") as file:
        total=int(response.headers.get("Content-Length","0")); count=0; report=0
        while chunk:=response.read(1024*1024):
            file.write(chunk); count+=len(chunk)
            if count-report>=64*1024*1024:
                print(f"{name}: {count//1048576} MiB / {total//1048576 if total else '?'} MiB",flush=True);report=count
        if total and count!=total: raise RuntimeError("Incomplete download")
    if not valid(temp,minimum): raise RuntimeError("Invalid GGUF")
    temp.replace(path)
def main():
    if len(sys.argv)>1 and sys.argv[1]=="download":
        for args in MODELS:fetch(*args)
        link=ROOT/"model.gguf"
        link.unlink(missing_ok=True)
        link.symlink_to(MODELS[0][0])
        print("Models ready.",flush=True)
    else:
        if not valid(ROOT/"model.gguf",MODELS[0][2]) or not valid(ROOT/"guard.gguf",400000000):
            raise SystemExit("Run model download first.")
        os.execv(sys.executable,[sys.executable,"-u","/app/gateway.py"])
if __name__=="__main__":main()
