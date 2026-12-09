import tempfile
from pathlib import Path
import unittest
import speech_model as s
from component_registry import component
class SpeechPolicy(unittest.TestCase):
    def test_sizes(self):
        for ram,expected in [(None,"base"),(8,"base"),(12,"base"),(16,"small"),(32,"small")]:
            self.assertEqual(s.recommended_size(ram),expected)
            self.assertEqual(len(component("whisper-"+expected+".bin")["sha256"]),64)
    def test_local_selection(self):
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            self.assertEqual(s.selected_directory(root).name,"whisper-tiny")
            (root/"speech-profile").write_text("small")
            self.assertEqual(s.selected_directory(root).name,"whisper-small")
            (root/"speech-profile").write_text("../other")
            with self.assertRaises(ValueError):s.selected_directory(root)
