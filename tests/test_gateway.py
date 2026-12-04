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
    def test_output_moderated(self):
        with patch("tutor.guard_safe",side_effect=[True,False]),patch("tutor.run_model",return_value="raw"):
            self.assertEqual(gateway.complete(self.body()),gateway.REFUSAL)
    def test_guard_fail_closed(self):
        with patch("tutor.guard_safe",return_value=False),patch("tutor.run_model") as model:
            self.assertEqual(gateway.complete(self.body()),gateway.REFUSAL)
            model.assert_not_called()
    def test_ocr(self):
        with patch("tutor.extract",return_value={"text":"Распознанное задание"}):
            q,extra=gateway.messages_to_text([{"role":"user","content":[{"type":"text","text":"Реши"},{"type":"image_url","image_url":{"url":"data:image/png;base64,AAAA"}}]}])
            self.assertEqual(q,"Реши")
            self.assertIn("Распознанное задание",extra)
    def test_unknown_model(self):
        with self.assertRaises(ValueError):
            gateway.complete({"model":"raw","messages":[{"role":"user","content":"test"}]})
