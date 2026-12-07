import importlib.util
import pathlib
import subprocess
import shutil
import os
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("release_update", ROOT / "portable" / "release_update.py")
u = importlib.util.module_from_spec(spec)
spec.loader.exec_module(u)

def release(tag, platforms, draft=False):
    base = f"https://github.com/{u.REPO}/releases/download/{tag}/"
    names = [f"StudyTutor-{tag}-{p}" for p in platforms] + ["SHA256SUMS.txt"]
    return {"tag_name": tag, "draft": draft, "assets": [{"name": n, "browser_download_url": base+n} for n in names]}

class ReleaseUpdateTests(unittest.TestCase):
    def test_select_platform_and_numeric_version(self):
        releases = [release("v0.7.0", ["macOS-arm64.zip"]), release("v0.6.10", ["Windows-x64.exe"]), release("v0.6.9", ["Windows-x64.exe"])]
        self.assertEqual(u.select_release(releases, "windows", "0.6.1")[0], "v0.6.10")
        self.assertEqual(u.select_release(releases, "macos", "0.6.1")[0], "v0.7.0")

    def test_no_downgrade_or_draft(self):
        self.assertIsNone(u.select_release([release("v0.6.0", ["macOS-arm64.zip"]),release("v1.0.0", ["macOS-arm64.zip"], True)], "macos", "0.6.1"))

    def test_reject_foreign_asset_url(self):
        r = release("v0.7.0", ["Windows-x64.exe"])
        r["assets"][0]["browser_download_url"] = "https://example.org/installer.exe"
        with self.assertRaises(ValueError):
            u.select_release([r], "windows", "0.6.1")

@unittest.skipUnless(os.name != 'nt' and shutil.which('bash'), 'POSIX Bash required')
class DiskPreflightTests(unittest.TestCase):
    def need(self, *args):
        return int(subprocess.check_output(["bash", "-c", 'source ./Install-Preflight.command; additional_gib "$@"', "--", *args], cwd=ROOT, text=True))

    def test_existing_install_not_charged_twice(self):
        self.assertEqual(self.need("2B","0","0","0","0","0","0"), 2)
        self.assertEqual(self.need("4B","0","0","1","0","0","0"), 8)

    def test_fresh_baseline(self):
        self.assertEqual(self.need("2B","1","1","1","1","1","1"), 20)
        self.assertEqual(self.need("4B","1","1","1","1","1","2"), 23)

if __name__ == "__main__":
    unittest.main()
