import unittest
from pathlib import Path
from unittest.mock import patch
import image_analysis
import tutor
import base64
import tempfile

class ImageTests(unittest.TestCase):
    def test_command_is_local(self):
        args=image_analysis.vision_command(Path("llama-mtmd-cli"),Path("qwen.gguf"),Path("mmproj.gguf"),Path("image.png"),"0")
        self.assertIn("--mmproj",args)
        self.assertIn("--image",args)
        self.assertNotIn("-hf",args)
    def test_ocr_and_vision_are_moderated(self):
        with tempfile.TemporaryDirectory() as work, patch("tutor.PRIVATE",Path(work)), patch("tutor.BASE",Path(work)), patch("tutor.image_analysis.ocr",return_value="school text"), patch("tutor.image_analysis.vision",return_value="unsafe description"), patch("tutor.guard_safe",side_effect=[True,False]):
            with self.assertRaises(ValueError):
                tutor.extract({"kind":"photo","data":base64.b64encode(b"\x89PNG\r\n\x1a\n").decode()})
