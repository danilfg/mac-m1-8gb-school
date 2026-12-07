import io
import json
import unittest
from unittest.mock import patch
import component_registry as registry
import download_model


class RegistryTests(unittest.TestCase):
    def test_locked_components(self):
        for name in ("qwen-2B.gguf", "qwen-4B.gguf", "guard.gguf"):
            item = registry.component(name)
            self.assertEqual(len(item["sha256"]), 64)
            self.assertTrue(item["source"].startswith("https://huggingface.co/"))

    def test_reject_foreign_package(self):
        with self.assertRaises(ValueError):
            registry.component("x", {"schema":1,"components":{"x":{"package":"someone/foreign","sha256":"a"*64}}})

    def test_mirror_checks_layer_digest(self):
        name = "guard.gguf"
        item = registry.component(name)
        token = io.BytesIO(b'{"token":"test"}')
        manifest = io.BytesIO(json.dumps({"layers":[{"digest":"sha256:"+item["sha256"],"size":item["minimum"],"annotations":{"org.opencontainers.image.title":name}}]}).encode())
        with patch.object(registry, "open_request", side_effect=[token, manifest]):
            url, token = registry.mirror(name)
        self.assertTrue(url.endswith("sha256:"+item["sha256"]))
        self.assertEqual(token, "test")

    def test_reject_wrong_layer(self):
        with patch.object(registry, "open_request", side_effect=[io.BytesIO(b'{"token":"test"}'), io.BytesIO(b'{"layers":[]}')]):
            with self.assertRaises(ValueError):
                registry.mirror("guard.gguf")

    def test_fallback_keeps_locked_digest(self):
        with patch.object(registry, "mirror", side_effect=OSError("unavailable")), patch.object(download_model, "download") as fetch:
            download_model.download_locked("guard.gguf", "test", log=lambda msg: None)
        args = fetch.call_args.args
        self.assertEqual(args[0], registry.component("guard.gguf")["source"])
        self.assertEqual(args[5], registry.component("guard.gguf")["sha256"])
