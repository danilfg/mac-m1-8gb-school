import importlib.util
import pathlib
import sys
import unittest
from unittest.mock import patch
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"portable"))
import windows_native as w

class WindowsLifecycleTests(unittest.TestCase):
    def test_waits_until_both_ports_closed(self):
        with patch.object(w,"signal_worker_stop") as signal,patch.object(w,"session_command",return_value="stopped"),patch.object(w,"listening",side_effect=[True,False,False,False]),patch.object(w.time,"sleep") as sleep:
            w.session_stop()
            self.assertEqual(signal.call_count,2)
            sleep.assert_called_once()
    def test_does_not_report_success_for_live_worker(self):
        with patch.object(w,"signal_worker_stop"),patch.object(w,"session_command",return_value="stopped"),patch.object(w,"listening",return_value=True),patch.object(w.time,"sleep"):
            with self.assertRaisesRegex(RuntimeError,"listening ports"):
                w.session_stop()
