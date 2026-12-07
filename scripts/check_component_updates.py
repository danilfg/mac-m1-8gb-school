"""Daily report of new upstream versions. Do not silently promote them."""
import json
import os
from pathlib import Path
import urllib.request
import urllib.error

ROOT = Path(__file__).resolve().parents[1]
lock = json.loads((ROOT/"components.json").read_text())
checks = {
    "llama.cpp": ("https://api.github.com/repos/ggml-org/llama.cpp/releases/latest", "b12142", "tag_name"),
    "uv": ("https://api.github.com/repos/astral-sh/uv/releases/latest", "0.13.10", "tag_name"),
    "Tesseract": ("https://api.github.com/repos/tesseract-ocr/tesseract/releases/latest", "5.5.3", "tag_name"),
    "Open WebUI": ("https://pypi.org/pypi/open-webui/json", "0.13.5", "info.version"),
    "Python": ("https://api.github.com/repos/python/cpython/releases/latest", "3.12", "tag_name"),
    "PyTorch": ("https://pypi.org/pypi/torch/json", "not locked independently", "info.version"),
    "Poppler": ("https://formulae.brew.sh/api/formula/poppler.json", "not locked independently", "versions.stable"),
    "Thonny": ("https://api.github.com/repos/thonny/thonny/releases/latest", "not locked independently", "tag_name"),
    "VS Code": ("https://api.github.com/repos/microsoft/vscode/releases/latest", "not locked independently", "tag_name"),
}


def get(url):
    headers={"User-Agent":"StudyTutor-component-audit"}
    if url.startswith("https://api.github.com/") and os.getenv("GH_TOKEN"):
        headers["Authorization"]="Bearer "+os.environ["GH_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=15) as response:
        return json.load(response)


def main():
    rows = ["| Component | Locked | Upstream |", "|---|---|---|"]
    for name,item in lock["components"].items():
        if not item["source"].startswith("https://huggingface.co/"):continue
        model, suffix=item["source"].split("/resolve/",1)
        repo=model.removeprefix("https://huggingface.co/")
        file=suffix.split("/",1)[1]
        try:
            info=get(f"https://huggingface.co/api/models/{repo}?blobs=true")
            current=next(x["lfs"]["sha256"] for x in info["siblings"] if x["rfilename"]==file)
            status=current[:12]+(" (same)" if current==item["sha256"] else " (review candidate)")
        except Exception as exc:
            status="Check unavailable"
        rows.append(f"| {name} | {item['sha256'][:12]} | {status} |")
    for name,(url,version,key) in checks.items():
        try:
            current=get(url)
            for part in key.split("."):current=current[part]
        except Exception:
            current="Check unavailable"
        rows.append(f"| {name} | {version} | {current} |")
    text="\n".join(rows)+"\n\nCandidates require compatibility and license review before changing the lock.\n"
    print(text)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a",encoding="utf-8") as file:file.write(text)


if __name__=="__main__":
    main()
