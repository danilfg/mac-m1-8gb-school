"""Only used by CI screenshots. Never bundled in the production app."""
from unittest.mock import patch
import gateway, tutor
def sample(model,prompt,n,guard=False):
    if guard: return "Safety: Safe\nCategories: None"
    if "Python" in prompt or "python" in prompt:
        return "## Цикл for в Python\n\nЦикл повторяет блок кода для каждого элемента.\n\n```python\nfor i in range(5):\n    print(i)\n```\n\nПопробуй изменить диапазон на range(1, 11)."
    return "## Сложение дробей\n\nСначала найди общий знаменатель.\n\n**Пример:** 1/3 + 1/6 = 2/6 + 1/6 = 3/6 = 1/2.\n\nПопробуй самостоятельно: 1/4 + 1/8."
with patch("tutor.run_model",side_effect=sample):
    gateway.ThreadingHTTPServer(("127.0.0.1",8765),gateway.Handler).serve_forever()
