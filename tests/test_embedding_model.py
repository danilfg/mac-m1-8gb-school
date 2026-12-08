import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import embedding_model as e

class LocalEmbeddingTests(unittest.TestCase):
    def test_partial_hub_snapshot_is_valid_for_local_model(self):
        with tempfile.TemporaryDirectory() as work,patch.object(e,"component",return_value={"revision":"pinned"}):
            hf=Path(work)/"hf"
            snapshot=hf/"hub"/("models--"+e.MODEL.replace("/","--"))/"snapshots"/"pinned"
            for name in e.CONFIGS+["model.safetensors"]:
                file=snapshot/name
                file.parent.mkdir(parents=True,exist_ok=True)
                file.write_bytes(b"fixture")
            self.assertEqual(e.local_model_path(hf),snapshot.resolve())
            self.assertFalse((snapshot/"onnx/model.onnx").exists())
            (snapshot/"config.json").unlink()
            with self.assertRaisesRegex(FileNotFoundError,"config.json"):
                e.local_model_path(hf)
