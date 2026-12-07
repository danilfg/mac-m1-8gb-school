import unittest
from neural_ocr import choose_reading, format_rows

class MergeTests(unittest.TestCase):
    def test_cyrillic_not_replaced_by_latin_approximation(self):
        self.assertEqual(choose_reading("Математика",0.95,"MaTeMaT a 42",0.90)[0],"Математика 42")
    def test_longer_cyrillic_reading(self):
        self.assertEqual(choose_reading("Математика 42",0.88,"MaTeMaT",0.99)[0],"Математика 42")
    def test_english(self):
        self.assertEqual(choose_reading("English",0.95,"English 42",0.96)[0],"English 42")
    def test_empty_recognizer(self):
        self.assertEqual(choose_reading("",0,"42",0.9)[0],"42")
    def test_separate_number_keeps_reading_order(self):
        self.assertEqual(format_rows([((120,0,150,20),"42",0.92),((0,0,100,20),"Математика",0.99)]),"Математика 42")
    def test_no_invented_digits(self):
        self.assertEqual(choose_reading("Физика",0.95,"Physics",0.9)[0],"Физика")

    def test_numeric_candidate_beats_noisy_latin_prefix(self):
        self.assertEqual(choose_reading("42",0.99973,"a 42",0.80263)[0],"42")
        self.assertEqual(choose_reading("a 42",0.80263,"42",0.99973)[0],"42")
    def test_confident_alphanumeric_expression_is_retained(self):
        self.assertEqual(choose_reading("42",0.8,"a 42",0.98)[0],"a 42")
    def test_low_confidence_isolated_noise(self):
        rows=[((0,0,100,20),"Математика",0.98367),((120,0,150,20),"42",0.99973),((160,0,175,20),"_",0.50578)]
        self.assertEqual(format_rows(rows),"Математика 42")
    def test_confident_math_operator_is_retained(self):
        rows=[((0,0,20,20),"42",0.99),((30,0,40,20),"+",0.93),((50,0,70,20),"17",0.99)]
        self.assertEqual(format_rows(rows),"42 + 17")
