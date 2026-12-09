import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"portable"))
# Tk isn't installed on every CI Linux interpreter; test the pure policy from
# the launcher without importing the platform-specific GUI.
import ast
path=Path(__file__).resolve().parents[1]/"portable"/"launcher.py"
tree=ast.parse(path.read_text(encoding="utf-8"))
namespace={}
for node in tree.body:
    if isinstance(node,ast.FunctionDef) and node.name in ("automatic_profile","effective_settings"):
        exec(compile(ast.Module(body=[node],type_ignores=[]),str(path),"exec"),namespace)
automatic=namespace["automatic_profile"]
settings=namespace["effective_settings"]

class InstallPolicyTests(unittest.TestCase):
    def test_auto_profile(self):
        for memory,expected in [(None,"2B"),(4,"2B"),(8,"2B"),(12,"2B"),(15,"2B"),(16,"4B"),(32,"4B"),(64,"4B")]:
            self.assertEqual(automatic(memory),expected)
    def test_collapsed_ignores_hidden_choices(self):
        self.assertEqual(settings(8,False,"4B","vision",(False,True),(True,False),False),("2B","hybrid",(True,False),True))
        self.assertEqual(settings(32,False,"2B","ocr",(True,True),(False,False),False),("4B","hybrid",(False,False),True))
    def test_expanded_respects_manual_choices(self):
        self.assertEqual(settings(32,True,"2B","ocr",(True,False),(False,False),False),("2B","ocr",(True,False),False))
