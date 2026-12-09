import unittest
import school_answers as s
import gateway
from unittest.mock import patch

class SchoolTests(unittest.TestCase):
    def test_reference_topics(self):
        for question in ("Разбери слово по морфемам","Чем предлог отличается от приставки?","Что такое корень слова?"):
            notes=s.reference_notes(question)
            self.assertIn("приставка — значимая часть слова",notes)
            self.assertIn("Предлог — отдельное служебное слово",notes)
        self.assertIn("go/went",s.reference_notes("Explain irregular verbs in Past Simple"))
        self.assertIn("кому? чему?",s.reference_notes("Как определить дательный падеж?"))
        self.assertEqual(s.reference_notes("Какая столица Франции?"),"")
    def test_topic_context_reaches_model_and_moderation(self):
        body={"model":"studytutor","messages":[{"role":"user","content":"Чем приставка отличается от предлога?"}]}
        with patch("tutor.guard_safe",return_value=True) as guard,patch("tutor.run_model",return_value="Приставка — часть слова.") as model:
            self.assertEqual(gateway.complete(body),"Приставка — часть слова.")
            self.assertIn("Предлог — отдельное служебное слово",model.call_args.args[1])
            self.assertEqual(guard.call_count,2)
    def test_exact_fractions(self):
        for q,a in [("Вычисли 2/3 + 4/6",r"\frac{4}{3}"),("2/3 × 4/6",r"\frac{4}{9}"),("5/6 - 1/4",r"\frac{7}{12}"),("3/4 ÷ 2/5",r"\frac{15}{8}")]:
            self.assertIn(a,s.exact_answer(q))
        self.assertIn("ноль",s.exact_answer("1/0 + 1/2"))
        self.assertIsNone(s.exact_answer("Explain 1/2 + 1/4 with extra context"))
    def test_math_render(self):
        self.assertEqual(s.normalize_math("$3\times6$"),r"$3\times6$")
        self.assertEqual(s.normalize_math("$3imes6$"),r"$3 \times 6$")
        self.assertEqual(s.normalize_math("sometimes \x60$3imes6$\x60"),"sometimes \x60$3imes6$\x60")
    def test_chemistry(self):
        self.assertIn("2H2 + O2 → 2H2O",s.exact_answer("Уравняй H2 + O2 -> H2O"))
        self.assertIn("4Fe + 3O2 → 2Fe2O3",s.exact_answer("Balance Fe + O2 -> Fe2O3"))
        self.assertIn("Ca(OH)2 + 2HCl → CaCl2 + 2H2O",s.exact_answer("Уравняй Ca(OH)2 + HCl -> CaCl2 + H2O"))
        self.assertIn("x=5",s.exact_answer("Реши уравнение 3x+7=22"))
        self.assertIn(r"\frac{4}{9}",s.exact_answer("Умножь 2/3 на 4/6"))
        self.assertIn(r"\frac{4}{3}",s.exact_answer("Объясни, как сложить 2/3 и 4/6"))
        self.assertIsNone(s.exact_answer("Уравняй A + O2 -> H2O"))
    def test_exact_answer_still_moderated(self):
        body={"model":"studytutor","messages":[{"role":"user","content":"2/3 + 4/6"}]}
        with patch("tutor.guard_safe",side_effect=[True,False]),patch("tutor.run_model") as model:
            self.assertEqual(gateway.complete(body),gateway.REFUSAL)
            model.assert_not_called()
