"""Publish immutable OCI mirrors; never advance the bundled lock automatically."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from component_registry import component

def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)

def publish(name):
    item = component(name)
    sha = item["sha256"]
    ref = f'ghcr.io/{item["package"]}:sha-{sha}'
    result = subprocess.run(["oras", "manifest", "fetch", ref], capture_output=True, text=True)
    if result.returncode == 0:
        layers = json.loads(result.stdout).get("layers", [])
        if any(layer.get("digest") == "sha256:" + sha and layer.get("annotations", {}).get("org.opencontainers.image.title") == name for layer in layers):
            print(f"Already published: {ref}", flush=True)
            return
        raise RuntimeError("Existing tag has a different payload; refusing to overwrite")
    with tempfile.TemporaryDirectory() as work:
        path = Path(work)
        run("curl", "--fail", "--location", "--retry", "5", "--retry-all-errors", "--proto", "=https", "--proto-redir", "=https", "--output", str(path/name), item["source"])
        with (path/name).open("rb") as file:
            if file.read(4) != b"GGUF":
                raise ValueError("Invalid model")
            file.seek(0)
            if hashlib.file_digest(file, "sha256").hexdigest() != sha:
                raise ValueError("Upstream changed: review and update components.json")
        if (path/name).stat().st_size < item["minimum"]:
            raise ValueError("Truncated model")
        for filename, key in (("LICENSE", "license_url"), ("UPSTREAM-README.md", "model_card")):
            run("curl", "--fail", "--location", "--retry", "3", "--proto", "=https", "--proto-redir", "=https", "--output", str(path/filename), item[key])
        (path/"NOTICE.txt").write_text(f'Unmodified mirrored GGUF from {item["source"]}\nSHA256: {sha}\nLicense: {item["license"]}\n', encoding="utf-8")
        run("oras", "push", "--image-spec", "v1.0", "--artifact-type", "application/vnd.studytutor.model.v1",
            "--annotation", "org.opencontainers.image.source=https://github.com/danilfg/mac-m1-8gb-school",
            "--annotation", "org.opencontainers.image.licenses=Apache-2.0",
            ref, name+":application/octet-stream", "LICENSE:text/plain", "UPSTREAM-README.md:text/markdown", "NOTICE.txt:text/plain", cwd=work)
        manifest = json.loads(subprocess.check_output(["oras", "manifest", "fetch", ref], text=True))
        if not any(layer.get("digest") == "sha256:"+sha for layer in manifest.get("layers", [])):
            raise ValueError("Published manifest digest mismatch")
    print(f"Published {ref}", flush=True)


if __name__ == "__main__":
    publish(sys.argv[1])
