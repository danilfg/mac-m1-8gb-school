import json
import sys
import threading
import time
import unittest
import urllib.request
from unittest.mock import patch
from http.server import ThreadingHTTPServer
import gateway
import tutor

class StreamTests(unittest.TestCase):
    def setUp(self):
        self.server=ThreadingHTTPServer(("127.0.0.1",0),gateway.Handler)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
        self.url="http://127.0.0.1:"+str(self.server.server_address[1])
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join()
    def request(self,path,payload):
        return urllib.request.build_opener(urllib.request.ProxyHandler({})).open(urllib.request.Request(self.url+path,data=json.dumps(payload,separators=(",",":")).encode(),headers={"Content-Type":"application/json","Host":gateway.HOST}),timeout=10)
    def test_chunk_roundtrip(self):
        text="Дроби: $$"+r"\frac{2}{3}"+"$$. "*20
        self.assertEqual("".join(gateway.approved_chunks(text)),text)
        self.assertGreater(len(list(gateway.approved_chunks(text))),1)
    def test_stream_after_moderation(self):
        text="Correct answer. "*8
        with patch("gateway.complete",return_value=text):
            with self.request("/v1/chat/completions",{"stream":True}) as r:
                lines=r.read().decode().splitlines()
        chunks=[json.loads(line[6:])["choices"][0]["delta"].get("content","") for line in lines if line.startswith("data: {")]
        self.assertEqual("".join(chunks),text)
        self.assertGreater(sum(bool(c) for c in chunks),1)
    def test_cancel_stops_actual_subprocess(self):
        event=threading.Event()
        tutor.REQUEST_LOCAL.cancel=event
        timer=threading.Timer(.25,event.set);timer.start()
        started=time.monotonic()
        try:
            with patch("tutor.model_timeout",return_value=60):
                with self.assertRaises(tutor.GenerationCancelled):
                    tutor.invoke_model([sys.executable,"-c","import time; time.sleep(60)"],False)
            self.assertLess(time.monotonic()-started,8)
        finally:
            timer.cancel();del tutor.REQUEST_LOCAL.cancel
    def test_cancel_endpoint(self):
        running=threading.Event()
        def fake(body):
            running.set()
            while True:
                tutor.check_cancelled()
                time.sleep(.02)
        data=[]
        def consume():
            with self.request("/v1/chat/completions",{"stream":True}) as r:data.append(r.read().decode())
        with patch("gateway.complete",side_effect=fake):
            t=threading.Thread(target=consume);t.start()
            self.assertTrue(running.wait(3))
            with self.request("/cancel",{}) as r:self.assertTrue(json.load(r)["cancelled"])
            t.join(5);self.assertFalse(t.is_alive())
        self.assertTrue(data and "[DONE]" in data[0])
