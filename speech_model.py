"""Install locked multilingual Whisper models, without any runtime downloads."""
import os
import hashlib
import shutil
import sys
import tempfile
from pathlib import Path
from component_registry import component
from download_model import download_locked

SIZES=("tiny","base","small")

def recommended_size(memory_gib):
    return "small" if memory_gib is not None and memory_gib>=16 else "base"

def selected_directory(base):
    base=Path(base)
    marker=base/"speech-profile"
    size=marker.read_text().strip() if marker.is_file() else "tiny"
    if size not in SIZES:raise ValueError("Invalid local speech model")
    return base/"webui-data"/("whisper-"+size)
FILES=["config.json","tokenizer.json","vocabulary.txt"]


def load(directory):
    from faster_whisper import WhisperModel
    return WhisperModel(str(directory),device="cpu",compute_type="int8",
                        cpu_threads=2,local_files_only=True)


def install(directory):
    from huggingface_hub import snapshot_download
    directory=Path(directory)
    directory.mkdir(parents=True,exist_ok=True)
    size=directory.name.removeprefix("whisper-")
    if size not in SIZES:raise ValueError("Invalid speech model directory")
    name="whisper-"+size+".bin"
    model_id="Systran/faster-whisper-"+size
    item=component(name)
    target=directory/"model.bin"
    def valid():
        if not target.is_file():return False
        with target.open("rb") as f:
            return hashlib.file_digest(f,"sha256").hexdigest()==item["sha256"]
    if not valid():
        download_locked(name,target)
    if not all((directory/name).is_file() for name in FILES):
        config=Path(snapshot_download(model_id,revision=item["revision"],allow_patterns=FILES))
        for name in FILES:
            source=config/name
            if not source.is_file():raise RuntimeError("Whisper configuration missing: "+name)
            with tempfile.NamedTemporaryFile(dir=directory,delete=False) as tmp:
                tmp_name=tmp.name
                with source.open("rb") as src:shutil.copyfileobj(src,tmp)
            os.replace(tmp_name,directory/name)
    model=load(directory)
    print("Local multilingual Whisper "+size+" ready",flush=True)


def transcribe(directory,sample,language=None):
    if language not in (None,"ru","en"):raise ValueError("Unsupported language")
    model=load(directory)
    segments,_=model.transcribe(str(sample),language=language,beam_size=5,vad_filter=True,condition_on_previous_text=False)
    return " ".join(segment.text.strip() for segment in segments).strip()


if __name__=="__main__":
    if len(sys.argv)==3:install(sys.argv[1]) if sys.argv[2]=="--install" else print(transcribe(sys.argv[1],sys.argv[2]))
    else:raise SystemExit("usage: speech_model.py directory --install|audio-file")
