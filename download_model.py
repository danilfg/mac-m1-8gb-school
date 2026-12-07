"""Download model weights and report bytes from the final HTTP response, not curl's redirect meter."""
import argparse
import json
import os
from pathlib import Path
import tempfile
import time
import urllib.request


def report(directory, name, phase, received=0, total=0):
    if not directory:
        return
    directory = Path(directory)
    fd, temporary = tempfile.mkstemp(prefix=".download-", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump({"name": name, "phase": phase, "received": received, "total": total}, file)
            os.fchmod(file.fileno(), 0o644)
        os.replace(temporary, directory / "download.json")
    finally:
        Path(temporary).unlink(missing_ok=True)


def transfer(response, target, progress, minimum=0):
    # urllib has already followed redirects; only the final payload length is relevant.
    length = response.headers.get("Content-Length", "")
    total = int(length) if length.isdigit() else 0
    received = 0
    if total and total < minimum:
        raise IOError("Model response is smaller than the minimum expected size")
    progress("downloading", received, total)
    last = time.monotonic()
    with target.open("wb") as file:
        while chunk := response.read(1024 * 1024):
            file.write(chunk)
            received += len(chunk)
            now = time.monotonic()
            if now - last >= 0.25:
                progress("downloading", received, total)
                last = now
    if total and received != total:
        raise IOError(f"Incomplete download: {received} of {total} bytes")
    if received < minimum:
        raise IOError("Model download is smaller than expected")
    progress("verifying", received, total)
    return received


def download(url, target, name, directory, minimum):
    if not url.startswith("https://"):
        raise ValueError("HTTPS required")
    target = Path(target)
    progress = lambda phase, received=0, total=0: report(directory, name, phase, received, total)
    for attempt in range(3):
        try:
            progress("connecting" if attempt == 0 else "retrying")
            req = urllib.request.Request(url, headers={"User-Agent": "StudyTutor", "Accept-Encoding": "identity"})
            with urllib.request.urlopen(req, timeout=60) as response:
                if not response.geturl().startswith("https://"):
                    raise ValueError("HTTPS redirect required")
                return transfer(response, target, progress, minimum)
        except (OSError, ValueError):
            target.unlink(missing_ok=True)
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    parser.add_argument("target")
    parser.add_argument("name")
    parser.add_argument("directory")
    parser.add_argument("minimum", type=int)
    args = parser.parse_args()
    download(args.url, args.target, args.name, args.directory, args.minimum)
