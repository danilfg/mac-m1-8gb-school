"""Read the bundled component lock and access public GHCR blobs without Docker."""
import json
import re
from pathlib import Path
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parent
REGISTRY = "https://ghcr.io"
ACCEPT = "application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json"


def component(name, catalog=None):
    lock = catalog if catalog is not None else json.loads((ROOT / "components.json").read_text(encoding="utf-8"))
    if lock.get("schema") != 1:
        raise ValueError("Unsupported component catalog")
    item = lock["components"][name]
    if not re.fullmatch(r"danilfg/studytutor-[a-z0-9-]+", item["package"]):
        raise ValueError("Unexpected registry package")
    if not re.fullmatch(r"[a-f0-9]{64}", item["sha256"]):
        raise ValueError("Invalid locked SHA256")
    return item


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).scheme != "https":
            raise ValueError("Insecure redirect")
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected and urllib.parse.urlsplit(newurl).netloc != "ghcr.io":
            redirected.remove_header("Authorization")
        return redirected


def open_request(url, headers=None, timeout=30):
    request = urllib.request.Request(url, headers=headers or {})
    return urllib.request.build_opener(SafeRedirect()).open(request, timeout=timeout)


def mirror(name):
    item = component(name)
    package, sha = item["package"], item["sha256"]
    scope = urllib.parse.urlencode({"service": "ghcr.io", "scope": f"repository:{package}:pull"})
    with open_request(f"{REGISTRY}/token?{scope}", timeout=12) as response:
        token = json.load(response)["token"]
    headers = {"Authorization": "Bearer " + token, "Accept": ACCEPT}
    with open_request(f"{REGISTRY}/v2/{package}/manifests/sha-{sha}", headers, timeout=12) as response:
        manifest = json.load(response)
    digest = "sha256:" + sha
    layers = [layer for layer in manifest.get("layers", []) if layer.get("digest") == digest and layer.get("annotations", {}).get("org.opencontainers.image.title") == name]
    if len(layers) != 1 or layers[0].get("size", 0) < item["minimum"]:
        raise ValueError("Mirror does not contain locked component")
    return f"{REGISTRY}/v2/{package}/blobs/{digest}", token


if __name__ == "__main__":
    import sys
    print(component(sys.argv[1])["sha256"])
