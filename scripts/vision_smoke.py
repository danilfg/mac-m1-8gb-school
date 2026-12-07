"""Real Qwen 2B image inference using the same locked runtime and projector."""
from pathlib import Path
import tempfile, tarfile, sys, subprocess

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from download_model import download_locked
from image_analysis import vision, vision_command
from neural_ocr import fixture

with tempfile.TemporaryDirectory() as directory:
    work=Path(directory)
    for name in ("llama-macos-arm64.tar.gz","qwen-2B.gguf","mmproj-2B.gguf"):
        download_locked(name,work/name)
    with tarfile.open(work/"llama-macos-arm64.tar.gz") as archive:
        archive.extractall(work,filter="data")
    binary=next(work.rglob("llama-mtmd-cli"))
    image=work/"question.png"
    fixture(image,"42 + 17")
    # Check every option against the exact locked executable, not the general llama-cli help.
    help_result=subprocess.run([str(binary),"--help"],capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=30)
    import re
    help_text=help_result.stdout+"\n"+help_result.stderr
    args=vision_command(binary,work/"qwen-2B.gguf",work/"mmproj-2B.gguf",image,"0")
    for flag in args[1::2]:
        if not re.search(r"(?<![\w-])"+re.escape(flag)+r"(?![\w-])",help_text):
            raise RuntimeError("Locked multimodal CLI does not advertise option: "+flag)
    try:
        text=vision(binary,work/"qwen-2B.gguf",work/"mmproj-2B.gguf",image,"0")
    except subprocess.CalledProcessError as exc:
        print("Vision stdout:",exc.stdout,flush=True)
        print("Vision stderr:",exc.stderr,flush=True)
        raise
    print("Vision:",text)
    if "42" not in text or "17" not in text:
        raise RuntimeError("Vision did not recognize both numbers")
