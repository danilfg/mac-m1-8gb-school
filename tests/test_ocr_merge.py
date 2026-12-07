import unittest
from neural_ocr import merge_rows

class MergeTests(unittest.TestCase):
    def test_unmatched_digits_are_retained(self):
        word=((0,0,100,20),"Математика",0.99)
        number=((120,0,150,20),"42",0.92)
        self.assertEqual(merge_rows([word],[number]),"Математика 42")
    def test_longer_reading_is_retained(self):
        box=(0,0,200,30)
        self.assertEqual(merge_rows([(box,"Математика",0.99)],[(box,"Математика 42",0.88)]),"Математика 42")
    def test_no_duplicate_overlapping_result(self):
        box=(0,0,100,20)
        self.assertEqual(merge_rows([(box,"English",0.95)],[(box,"English",0.96)]),"English")
    def test_empty_recognizer_does_not_remove_other_language(self):
        self.assertEqual(merge_rows([], [((0,0,100,20),"42",0.9)]),"42")
