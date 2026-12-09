"""Select and checksum platform-specific installers from the official repository."""
import hashlib
import json
import re
import sys
import urllib.request
from pathlib import Path

REPO = "danilfg/mac-m1-8gb-school"
API = f"https://api.github.com/repos/{REPO}/releases?per_page=50"
VERSION = "0.8.12"
TAG = re.compile(r"v(\d+)\.(\d+)\.(\d+)$")


def version_tuple(text):
    match = TAG.fullmatch("v" + text.removeprefix("v"))
    if not match:
        raise ValueError("Invalid version")
    return tuple(map(int, match.groups()))


def select_release(releases, platform, current=VERSION):
    suffix = {"windows": "Windows-x64.exe", "macos": "macOS-arm64.zip"}[platform]
    candidates = []
    for release in releases:
        tag = release.get("tag_name", "")
        if release.get("draft") or not TAG.fullmatch(tag) or version_tuple(tag) <= version_tuple(current):
            continue
        name = f"StudyTutor-{tag}-{suffix}"
        assets = {asset["name"]: asset for asset in release.get("assets", []) if asset.get("name")}
        if name in assets and "SHA256SUMS.txt" in assets:
            candidates.append((version_tuple(tag), tag, name, assets))
    if not candidates:
        return None
    _, tag, name, assets = max(candidates, key=lambda x: x[0])
    prefix = f"https://github.com/{REPO}/releases/download/{tag}/"
    for asset in (name, "SHA256SUMS.txt"):
        if assets[asset].get("browser_download_url") != prefix + asset:
            raise ValueError("Unexpected release asset URL")
    return tag, name, prefix


def open_url(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "StudyTutor-Updater"}), timeout=45)


def fetch_update(platform, directory, current=VERSION, report=print):
    with open_url(API) as response:
        selected = select_release(json.load(response), platform, current)
    if not selected:
        report("No newer published installer for this platform.")
        return None
    tag, name, prefix = selected
    directory = Path(directory)
    with open_url(prefix + "SHA256SUMS.txt") as response:
        manifest = response.read(65537)
    if len(manifest) > 65536:
        raise ValueError("Invalid checksum manifest")
    matches = []
    for line in manifest.decode("utf-8").splitlines():
        match = re.fullmatch(r"([0-9a-fA-F]{64}) [ *](.+)", line)
        if match and match[2] == name:
            matches.append(match[1].lower())
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous installer checksum")
    target = directory / name
    partial = target.with_suffix(target.suffix + ".part")
    digest = hashlib.sha256()
    report(f"Downloading {name}")
    try:
        with open_url(prefix + name) as response, partial.open("xb") as file:
            while chunk := response.read(1024 * 1024):
                digest.update(chunk)
                file.write(chunk)
        if digest.hexdigest() != matches[0]:
            raise ValueError("Release SHA256 mismatch")
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)
    return target


if __name__ == "__main__":
    result = fetch_update(sys.argv[1], sys.argv[2], sys.argv[3], lambda msg: print(msg, file=sys.stderr))
    if result:
        print(result)
