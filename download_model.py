"""Download model weights and report bytes from the final HTTP response, not curl's redirect meter."""
import argparse
import json
import hashlib
import http.client
import re
import urllib.error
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


def transfer(response, target, progress, minimum=0, offset=0):
    length = response.headers.get("Content-Length", "")
    total = int(length) if length.isdigit() else 0
    received = 0
    mode = "wb"
    if getattr(response, "status", 200) == 206:
        match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", response.headers.get("Content-Range", ""))
        if not match or int(match[1]) != offset or int(match[2]) != int(match[3])-1:
            raise IOError("Invalid resume range")
        total = int(match[3])
        if length.isdigit() and int(length) != total-offset:
            raise IOError("Invalid partial payload length")
        received = offset
        mode = "ab" if offset else "wb"
    if total and total < minimum:
        raise IOError("Model response is smaller than the minimum expected size")
    progress("downloading", received, total)
    last = time.monotonic()
    with target.open(mode) as file:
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


def download(url, target, name, directory, minimum, expected="", opener=None, token="", callback=None):
    if not url.startswith("https://"):
        raise ValueError("HTTPS required")
    target = Path(target)
    if expected and not re.fullmatch("[0-9a-f]{64}", expected):
        raise ValueError("Invalid expected checksum")
    # Resume only when the expected upstream content hash identifies the exact file.
    partial = target.with_name(target.name + "." + (expected or "unverified") + ".part")
    if not expected:
        partial.unlink(missing_ok=True)
    def progress(phase, received=0, total=0):
        report(directory, name, phase, received, total)
        if callback: callback(phase, received, total)
    for attempt in range(5):
        try:
            offset = partial.stat().st_size if expected and partial.exists() else 0
            progress("connecting" if attempt == 0 else "retrying", offset)
            if offset >= minimum:
                progress("verifying", offset)
                with partial.open("rb") as file:
                    complete = hashlib.file_digest(file, "sha256").hexdigest() == expected
                if complete:
                    partial.replace(target)
                    return offset
            headers = {"User-Agent": "StudyTutor", "Accept-Encoding": "identity"}
            if offset:
                headers["Range"] = f"bytes={offset}-"
            req = urllib.request.Request(url, headers=headers)
            if token:
                req.add_unredirected_header("Authorization", "Bearer " + token)
            with (opener(req, timeout=60) if opener else urllib.request.urlopen(req, timeout=60)) as response:
                if not response.geturl().startswith("https://"):
                    raise ValueError("HTTPS redirect required")
                received = transfer(response, partial, progress, minimum, offset)
            if expected:
                with partial.open("rb") as file:
                    if hashlib.file_digest(file, "sha256").hexdigest() != expected:
                        partial.unlink(missing_ok=True)
                        raise IOError("Model checksum mismatch")
            partial.replace(target)
            return received
        except (OSError, ValueError, http.client.HTTPException) as exc:
            if not expected or isinstance(exc, urllib.error.HTTPError) and exc.code == 416:
                partial.unlink(missing_ok=True)
            if attempt == 4:
                raise
            time.sleep(min(8, 2 ** attempt))


def download_locked(name, target, directory="", callback=None, log=print):
    from component_registry import component, mirror, SafeRedirect
    locked = component(name)
    expected = locked["sha256"]
    try:
        url, token = mirror(name)
        log("GitHub Packages: " + name)
        return download(url, target, name, directory, locked["minimum"], expected, urllib.request.build_opener(SafeRedirect()).open, token, callback)
    except (OSError, ValueError, KeyError, http.client.HTTPException) as exc:
        # Keep the digest-identical partial file for resuming at the origin.
        log(f"Package unavailable; trying locked upstream: {exc}")
        return download(locked["source"], target, name, directory, locked["minimum"], expected, urllib.request.build_opener(SafeRedirect()).open, callback=callback)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    parser.add_argument("target")
    parser.add_argument("name")
    parser.add_argument("directory")
    parser.add_argument("minimum", type=int)
    parser.add_argument("--sha256", default="")
    args = parser.parse_args()
    download_locked(args.name, args.target, args.directory)
