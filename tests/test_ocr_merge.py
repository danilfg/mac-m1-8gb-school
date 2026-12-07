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
