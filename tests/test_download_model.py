import io
import json
from pathlib import Path
import tempfile
import unittest

from download_model import report, transfer


class Response(io.BytesIO):
    def __init__(self, data, length=None):
        super().__init__(data)
        self.headers = {} if length is None else {"Content-Length": str(length)}


class DownloadTests(unittest.TestCase):
    def test_final_payload_length_and_phase(self):
        with tempfile.TemporaryDirectory() as directory:
            events = []
            target = Path(directory) / "model.gguf"
            data = b"GGUF" + b"x" * 2048
            transfer(Response(data, len(data)), target, lambda *args: events.append(args))
            self.assertEqual(events[0], ("downloading", 0, len(data)))
            self.assertEqual(events[-1], ("verifying", len(data), len(data)))
            self.assertEqual(target.read_bytes(), data)

    def test_unknown_length_does_not_invent_total(self):
        with tempfile.TemporaryDirectory() as directory:
            events = []
            transfer(Response(b"GGUF"), Path(directory) / "model.gguf", lambda *args: events.append(args))
            self.assertEqual(events[0], ("downloading", 0, 0))
            self.assertEqual(events[-1], ("verifying", 4, 0))

    def test_truncated_response_cannot_finish(self):
        with tempfile.TemporaryDirectory() as directory:
            events = []
            with self.assertRaises(OSError):
                transfer(Response(b"GGUF", 100), Path(directory) / "model.gguf", lambda *args: events.append(args))
            self.assertFalse(any(event[0] == "verifying" for event in events))

    def test_redirect_sized_payload_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(OSError):
                transfer(Response(b"tiny", 4), Path(directory) / "model.gguf", lambda *args: None, minimum=1000)

    @unittest.skipIf(__import__("os").name == "nt", "POSIX file permissions")
    def test_state_is_structured_and_readable(self):
        with tempfile.TemporaryDirectory() as directory:
            report(directory, "qwen-2B.gguf", "downloading", 377, 1300)
            state = json.loads((Path(directory) / "download.json").read_text())
            self.assertEqual(state, {"name":"qwen-2B.gguf","phase":"downloading","received":377,"total":1300})


class ResumeTests(unittest.TestCase):
    def test_partial_content_appends_at_matching_offset(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "model.gguf"
            target.write_bytes(b"GGUF")
            response = Response(b"1234", 4)
            response.status = 206
            response.headers["Content-Range"] = "bytes 4-7/8"
            events = []
            transfer(response, target, lambda *args: events.append(args), offset=4)
            self.assertEqual(target.read_bytes(), b"GGUF1234")
            self.assertEqual(events[0], ("downloading", 4, 8))
            self.assertEqual(events[-1], ("verifying", 8, 8))

    def test_ignored_range_restarts_without_corrupting_file(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "model.gguf"
            target.write_bytes(b"OLD")
            transfer(Response(b"GGUF1234", 8), target, lambda *args: None, offset=3)
            self.assertEqual(target.read_bytes(), b"GGUF1234")

    def test_wrong_range_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "model.gguf"
            target.write_bytes(b"GGUF")
            response = Response(b"1234", 4)
            response.status = 206
            response.headers["Content-Range"] = "bytes 3-6/7"
            with self.assertRaises(OSError):
                transfer(response, target, lambda *args: None, offset=4)
            self.assertEqual(target.read_bytes(), b"GGUF")
