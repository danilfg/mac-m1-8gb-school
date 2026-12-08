import unittest
from unittest.mock import patch
import gateway

class GatewayTests(unittest.TestCase):
    def body(self,q="Объясни дроби",**kwargs):
        return dict(model=gateway.MODEL,messages=[dict(role="user",content=q)],**kwargs)
    def test_denies_tools(self):
        with self.assertRaises(ValueError):
            gateway.complete(self.body(tools=[{"type":"function"}]))
    def test_rejects_external_image(self):
        with self.assertRaises(ValueError):
            gateway.messages_to_text([{"role":"user","content":[{"type":"image_url","image_url":{"url":"https://example.com/image.jpg"}}]}])
    def test_explicit_search_only(self):
        with patch("tutor.guard_safe",return_value=True),patch("tutor.run_model",return_value="Ответ"),patch("tutor.search",return_value=([],"Нет результатов")) as search:
            self.assertEqual(gateway.complete(self.body()),"Ответ")
            search.assert_not_called()
            self.assertIn("Нет результатов",gateway.complete(self.body("/поиск Python цикл")))
            search.assert_called_once_with("Python цикл","code")
    def test_response_budget_does_not_change_guard(self):
        with patch("tutor.guard_safe",return_value=True) as guard,patch("tutor.run_model",return_value="Ответ") as model:
            gateway.complete(self.body("Привет"))
            self.assertEqual(model.call_args.args[2],64)
            self.assertEqual(guard.call_count,2)
            gateway.complete(self.body(max_tokens=128))
            self.assertEqual(model.call_args.args[2],128)
            gateway.complete(self.body(max_completion_tokens=120))
            self.assertEqual(model.call_args.args[2],120)
            gateway.complete(self.body())
            self.assertEqual(model.call_args.args[2],500)
        for bad in (0,-1,True,"128"):
            with self.assertRaises(ValueError): gateway.complete(self.body(max_tokens=bad))

    def test_output_moderated(self):
        with patch("tutor.guard_safe",side_effect=[True,False]),patch("tutor.run_model",return_value="raw"):
            self.assertEqual(gateway.complete(self.body()),gateway.REFUSAL)
    def test_guard_fail_closed(self):
        with patch("tutor.guard_safe",return_value=False),patch("tutor.run_model") as model:
            self.assertEqual(gateway.complete(self.body()),gateway.REFUSAL)
            model.assert_not_called()
    def test_cli_marker_safe_chat_and_output_moderation(self):
        import tempfile
        from pathlib import Path
        from subprocess import CompletedProcess
        def completed(text):
            return CompletedProcess([],0,stdout=text,stderr="")
        with tempfile.TemporaryDirectory() as work,patch("tutor.PRIVATE",Path(work)),patch("tutor.subprocess.run",side_effect=[
            completed("Safety: Safe\nCategories: None [end of text]"),
            completed("Привет! Чем могу помочь? [end of text]"),
            completed("Safety: Safe\nCategories: None\nRefusal: No [end of text]"),
        ]) as run:
            self.assertEqual(gateway.complete(self.body("Привет")),"Привет! Чем могу помочь?")
            self.assertEqual(run.call_count,3)
        with tempfile.TemporaryDirectory() as work,patch("tutor.PRIVATE",Path(work)),patch("tutor.subprocess.run",side_effect=[
            completed("Safety: Safe\nCategories: None [end of text]"),
            completed("raw response [end of text]"),
            completed("Safety: Unsafe\nCategories: Violent\nRefusal: No [end of text]"),
        ]):
            self.assertEqual(gateway.complete(self.body()),gateway.REFUSAL)

    def test_moderation_logs_stage_without_private_content(self):
        import io
        from contextlib import redirect_stderr
        question="Private synthetic question"
        for stage,decisions,context in (
            ("question",[False],[]),
            ("context",[True,False],[{"role":"system","content":"Private context"}]),
            ("response",[True,False],[]),
        ):
            body=self.body(question)
            body["messages"]=context+body["messages"]
            buffer=io.StringIO()
            with patch("tutor.guard_safe",side_effect=decisions),patch("tutor.run_model",return_value="Private generated response"),redirect_stderr(buffer):
                self.assertEqual(gateway.complete(body),gateway.REFUSAL)
            self.assertIn("stage="+stage,buffer.getvalue())
            self.assertNotIn("Private",buffer.getvalue())

    def test_ocr(self):
        with patch("tutor.extract",return_value={"text":"Распознанное задание"}):
            q,extra=gateway.messages_to_text([{"role":"user","content":[{"type":"text","text":"Реши"},{"type":"image_url","image_url":{"url":"data:image/png;base64,AAAA"}}]}])
            self.assertEqual(q,"Реши")
            self.assertIn("Распознанное задание",extra)
    def test_unknown_model(self):
        with self.assertRaises(ValueError):
            gateway.complete({"model":"raw","messages":[{"role":"user","content":"test"}]})
