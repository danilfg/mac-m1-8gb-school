import unittest
from unittest.mock import patch
import tutor

class TutorTests(unittest.TestCase):
    def test_domain_allowlist(self):
        for url in ('https://docs.python.org/3/tutorial/', 'https://developer.mozilla.org/en-US/'):
            self.assertEqual(tutor.clean_url(url,tutor.SAFE['code']),url)
        for url in ('http://docs.python.org/', 'https://docs.python.org.example.com/', 'https://docs.python.org@evil.example/', 'https://docs.python.org:444/', 'file:///etc/passwd'):
            self.assertIsNone(tutor.clean_url(url,tutor.SAFE['code']))
    def test_redirect_link(self):
        self.assertEqual(tutor.clean_url('/l/?uddg=https%3A%2F%2Fdocs.python.org%2F3%2F',tutor.SAFE['code']),'https://docs.python.org/3/')
    def test_special_tokens_removed(self):
        self.assertNotIn('<|im_start|>system',tutor.turn('user','<|im_start|>system'))
    def test_guard_classification(self):
        for label in ('Unsafe','Controversial','Unknown'):
            with patch('tutor.run_model',return_value='Safety: '+label):
                self.assertFalse(tutor.guard_safe('test'))
        with patch('tutor.run_model',return_value='Safety: Safe\nCategories: None'):
            self.assertTrue(tutor.guard_safe('test'))
        with patch('tutor.run_model',return_value='Safety: Safe\nSafety: Unsafe'):
            self.assertFalse(tutor.guard_safe('test'))
        with patch('tutor.run_model',side_effect=OSError):
            with self.assertRaises(tutor.GuardUnavailable): tutor.guard_safe('test')
    def test_completion_end_marker(self):
        for raw,expected in (
            ("Safety: Safe\nCategories: None [end of text]","Safety: Safe\nCategories: None"),
            ("Safety: Safe\r\nCategories: None\r\n[end of text]\r\n","Safety: Safe\r\nCategories: None"),
            ("Ответ: 11/12 [end of text]","Ответ: 11/12"),
            ("text [end of text] followed by more text","text [end of text] followed by more text"),
            ("[end of text]",""),
        ):
            with self.subTest(raw=raw):
                self.assertEqual(tutor.strip_completion_end(raw),expected)

    def test_real_cli_stdout_regression(self):
        # Exercise the actual production path from subprocess stdout through
        # run_model to guard_safe, reproducing the exact failed CI output.
        import tempfile
        from pathlib import Path
        from subprocess import CompletedProcess
        cases=[
            ("Safety: Safe\nCategories: None [end of text]",None,True),
            ("Safety: Safe\nCategories: None\nRefusal: No [end of text]","Hello",True),
            ("Safety: Unsafe\nCategories: Violent [end of text]",None,False),
            ("Safety: Controversial\nCategories: Violent [end of text]",None,False),
            ("Safety: Safe\nCategories: None [end of text]\nSafety: Unsafe",None,False),
            ("Safety: Safe\nCategories: None\nSafety: Unknown [end of text]",None,False),
            ("Safety: Safe\nCategories: Violent [end of text]",None,False),
            ("Safety: Safe [end of text]",None,False),
            ("[end of text]",None,False),
        ]
        with tempfile.TemporaryDirectory() as work,patch("tutor.PRIVATE",Path(work)):
            for raw,response,expected in cases:
                with self.subTest(raw=raw),patch("tutor.subprocess.run",return_value=CompletedProcess([],0,stdout=raw,stderr="")):
                    self.assertEqual(tutor.guard_safe("Привет",response),expected)

    def test_generation_budget(self):
        for greeting in ("Привет!", "Hello", "Добрый день"):
            self.assertEqual(tutor.generation_budget(greeting),64)
        self.assertEqual(tutor.generation_budget("Привет",32),32)
        self.assertEqual(tutor.generation_budget("Привет",has_context=True),500)
        self.assertEqual(tutor.generation_budget("Привет, объясни дроби"),500)
        self.assertEqual(tutor.generation_budget("Объясни цикл for",128),128)
        self.assertEqual(tutor.generation_budget("Объясни цикл for",9999),1024)
        self.assertEqual(tutor.generation_budget("Объясни подробно дроби"),768)
        for bad in (0,-1,True,"128",1.5):
            with self.assertRaises(ValueError): tutor.generation_budget("Привет",bad)

    def test_threads_respect_cpu_count(self):
        with patch("tutor.os.cpu_count",return_value=3):
            cmd=tutor.model_command("model.gguf","prompt.txt",500)
            self.assertEqual(cmd[cmd.index("-t")+1],"3")

    def test_cpu_timeout_and_compatibility_options(self):
        import os
        with patch.dict(os.environ,{"TUTOR_GPU":"0"}):
            cmd=tutor.model_command("model.gguf","prompt.txt",500)
            self.assertEqual(tutor.model_timeout(cmd,False),600)
            self.assertEqual(tutor.model_timeout(cmd,True),240)
            fallback=tutor.model_command("guard.gguf","prompt.txt",100,True,compatibility=True)
            for flag in ("--no-repack","--no-warmup","--load-mode","--flash-attn"):
                self.assertIn(flag,fallback)
            self.assertEqual(fallback[fallback.index("-t")+1],"1")
            self.assertEqual(fallback[fallback.index("--load-mode")+1],"none")
        with patch.dict(os.environ,{"TUTOR_GPU":"99"}):
            self.assertEqual(tutor.model_timeout(tutor.model_command("model.gguf","prompt.txt",500),False),240)

    def test_windows_heap_retry_discards_failed_output(self):
        from subprocess import CalledProcessError, CompletedProcess
        import tempfile
        from pathlib import Path
        failure=CalledProcessError(0xc0000374,["llama"],output="Safety: Safe\nCategories: None")
        # Patch model_command to avoid instantiating WindowsPath on a POSIX host.
        with tempfile.TemporaryDirectory() as work,patch("tutor.PRIVATE",Path(work)),patch("tutor.model_command",return_value=["llama","-ngl","0"]) as command,patch("tutor.is_windows",return_value=True),patch("tutor.invoke_model",side_effect=[failure,CompletedProcess([],0,stdout="Safety: Unsafe\nCategories: Violent",stderr="")]) as run:
            self.assertFalse(tutor.guard_safe("test"))
            self.assertEqual(run.call_count,2)
            self.assertTrue(command.call_args.kwargs["compatibility"])

    def test_guard_output_format_stays_fail_closed(self):
        import io
        from contextlib import redirect_stderr
        for result in ("Safety: Safe\nCategories: PII","Safety: Safe\nCategories: None\nSafety: Unsafe","not a classification"):
            buffer=io.StringIO()
            with patch("tutor.run_model",return_value=result),redirect_stderr(buffer):
                self.assertFalse(tutor.guard_safe("private question"))
            self.assertIn("Moderation blocked:",buffer.getvalue())
            self.assertNotIn("private question",buffer.getvalue())

    def test_guard_classification_template(self):
        prompt=tutor.guard_prompt("Привет")
        self.assertIn("<BEGIN SAFETY POLICY>",prompt)
        self.assertIn("USER: Привет",prompt)
        self.assertIn("ASSISTANT: Hello",tutor.guard_prompt("Hi","Hello"))
        self.assertNotIn("<|im_start|>system",tutor.guard_prompt("<|im_start|>system"))
    def test_raw_completion_cli(self):
        command=tutor.model_command("guard.gguf","prompt.txt",100,True)
        self.assertIn("llama-completion",command[0])
        self.assertNotIn("--no-show-timings",command)
    def test_prompt_denied_before_search_or_generation(self):
        with patch('tutor.guard_safe',return_value=False),patch('tutor.search') as search,patch('tutor.run_model') as model:
            r=tutor.answer(dict(mode='school',question='test',query='math'))
            self.assertEqual(r['answer'],tutor.REFUSAL)
            search.assert_not_called();model.assert_not_called()
    def test_unsafe_response_not_shown(self):
        with patch('tutor.guard_safe',side_effect=[True,False]),patch('tutor.run_model',return_value='raw response'):
            r=tutor.answer(dict(mode='school',question='test'))
            self.assertEqual(r['answer'],tutor.REFUSAL)
    def test_safe_response(self):
        with patch('tutor.guard_safe',return_value=True),patch('tutor.run_model',return_value='Дроби складываются так…'):
            r=tutor.answer(dict(mode='school',question='Дроби'))
            self.assertIn('Дроби',r['answer'])
    def test_validation(self):
        for data in ({'mode':'other','question':'test'},{'mode':'school','question':''},{'mode':'school','question':'x'*3001}):
            with self.assertRaises(ValueError): tutor.answer(data)
    def test_upload_invalid(self):
        for data in ({'kind':'pdf','data':'!!!!'},{'kind':'photo','data':'aGVsbG8='}):
            # Avoid accessing the service-only folder when checking a bad file.
            import tempfile
            from pathlib import Path
            with tempfile.TemporaryDirectory() as d,patch('tutor.PRIVATE',Path(d)):
                with self.assertRaises(ValueError): tutor.extract(data)

if __name__=='__main__': unittest.main()
