"""Install the exact signed-by-digest GHCR runtime used in macOS CI."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
from component_registry import component
from download_model import download_locked

NAME="llama-macos-arm64.tar.gz"


def install(base):
    if os.geteuid()!=0:raise PermissionError("Administrator authorization required")
    base=Path(base)
    item=component(NAME)
    target=base/"llama"
    marker=target/".component-sha256"
    binaries=("llama-completion","llama-mtmd-cli")
    if marker.is_file() and marker.read_text().strip()==item["sha256"] and all((target/name).is_file() and os.access(target/name,os.X_OK) for name in binaries):
        print("Already installed: locked llama.cpp runtime",flush=True)
        return
    cache=base/"downloads"
    cache.mkdir(mode=0o700,exist_ok=True)
    archive=cache/NAME
    def digest(path):
        with path.open("rb") as file:return hashlib.file_digest(file,"sha256").hexdigest()
    if not archive.is_file() or digest(archive)!=item["sha256"]:
        download_locked(NAME,archive)
    if digest(archive)!=item["sha256"]:raise RuntimeError("Runtime digest mismatch")
    with tempfile.TemporaryDirectory(prefix=".llama-",dir=base) as work:
        work=Path(work)
        with tarfile.open(archive) as source:source.extractall(work,filter="data")
        binary=next(work.rglob("llama-completion"))
        folder=binary.parent
        for name in binaries:
            path=folder/name
            if not path.is_file() or not os.access(path,os.X_OK):raise RuntimeError("Runtime missing "+name)
        subprocess.run([str(binary),"--version"],check=True,timeout=60)
        (folder/".component-sha256").write_text(item["sha256"]+"\n",encoding="ascii")
        previous=base/".llama-previous"
        if previous.exists():shutil.rmtree(previous)
        if target.exists():os.replace(target,previous)
        try:
            os.replace(folder,target)
        except Exception:
            if previous.exists():os.replace(previous,target)
            raise
        if previous.exists():shutil.rmtree(previous)
    archive.unlink(missing_ok=True)
    print("Locked llama.cpp runtime installed",flush=True)


if __name__=="__main__":
    install(sys.argv[1])
