"""Install locked multilingual Whisper Tiny, without any runtime downloads."""
import os
import hashlib
import shutil
import sys
import tempfile
from pathlib import Path
from component_registry import component
from download_model import download_locked

MODEL="Systran/faster-whisper-tiny"
FILES=["config.json","tokenizer.json","vocabulary.txt"]


def load(directory):
    from faster_whisper import WhisperModel
    return WhisperModel(str(directory),device="cpu",compute_type="int8",
                        cpu_threads=2,local_files_only=True)


def install(directory):
    from huggingface_hub import snapshot_download
    directory=Path(directory)
    directory.mkdir(parents=True,exist_ok=True)
    item=component("whisper-tiny.bin")
    target=directory/"model.bin"
    def valid():
        if not target.is_file():return False
        with target.open("rb") as f:
            return hashlib.file_digest(f,"sha256").hexdigest()==item["sha256"]
    if not valid():
        download_locked("whisper-tiny.bin",target)
    if not all((directory/name).is_file() for name in FILES):
        config=Path(snapshot_download(MODEL,revision=item["revision"],allow_patterns=FILES))
        for name in FILES:
            source=config/name
            if not source.is_file():raise RuntimeError("Whisper configuration missing: "+name)
            with tempfile.NamedTemporaryFile(dir=directory,delete=False) as tmp:
                tmp_name=tmp.name
                with source.open("rb") as src:shutil.copyfileobj(src,tmp)
            os.replace(tmp_name,directory/name)
    model=load(directory)
    print("Local multilingual Whisper model ready",flush=True)


def transcribe(directory,sample):
    model=load(directory)
    segments,_=model.transcribe(str(sample),language="en",beam_size=1,vad_filter=False)
    return " ".join(segment.text.strip() for segment in segments).strip()


if __name__=="__main__":
    if len(sys.argv)==3:install(sys.argv[1]) if sys.argv[2]=="--install" else print(transcribe(sys.argv[1],sys.argv[2]))
    else:raise SystemExit("usage: speech_model.py directory --install|audio-file")
