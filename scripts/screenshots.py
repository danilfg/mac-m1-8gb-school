"""Capture the actual StudyTutor web UI with deterministic synthetic demo data.

No LLM weights, personal data or real search requests are used.
Run: python -m pip install playwright; python -m playwright install chromium;
     python scripts/screenshots.py
"""
from pathlib import Path
import base64
import os
import sys
import threading
from unittest.mock import patch
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import tutor

OUT = ROOT / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)

MATH = """Чтобы сложить дроби с разными знаменателями, нужно сначала привести их к общему знаменателю.

Например: 1/3 + 1/6.
1. Общий знаменатель — 6.
2. Умножаем числитель и знаменатель первой дроби на 2: 1/3 = 2/6.
3. Складываем числители: 2/6 + 1/6 = 3/6.
4. Сокращаем дробь: 3/6 = 1/2.

Попробуй самостоятельно: 1/4 + 1/8. Какой общий знаменатель выберешь?"""
CODE = """Ошибка в первой строке: после range(5) не хватает двоеточия.

В Python двоеточие начинает блок инструкций цикла. Проверь также отступ перед print(i).

Исправленный пример:

for i in range(5):
    print(i)

Результат — числа от 0 до 4, каждое на новой строке.

Задание: измени цикл так, чтобы он печатал числа от 1 до 10."""
BOOK = """По учебнику: имя существительное — самостоятельная часть речи, которая обозначает предмет и отвечает на вопросы «кто?» и «что?».

Примеры: ученик, книга, город, дерево.

В предложении «Ученик читает книгу» найди два существительных и задай к ним вопросы."""
def demo_model(model, prompt, n, guard=False):
    if guard:
        return "Safety: Safe\nCategories: None"
    if "range(5)" in prompt:
        return CODE
    if "существительное" in prompt.lower():
        return BOOK
    return MATH

def demo_extract(data):
    if data["kind"] == "pdf":
        return {"text": "Русский язык. Учебный пример.\nИмя существительное — самостоятельная часть речи. Обозначает предмет, отвечает на вопросы кто? что?.\nПримеры: книга, ученик, дерево.", "note": "Демонстрационные данные."}
    return {"text": "Найди в предложении имена существительные: Ученик читает книгу.", "note": "Демонстрационное распознавание."}

def shot(page, filename):
    page.screenshot(path=str(OUT / filename), full_page=True, animations="disabled")
    print("Saved", filename)

def ask(page, question=None):
    if question is not None:
        page.locator("#question").fill(question)
    page.locator("#ask").click()
    page.locator(".message.assistant").last.wait_for(state="visible")
    page.locator("#ask").wait_for(state="visible")

with patch("tutor.run_model", side_effect=demo_model), patch("tutor.extract", side_effect=demo_extract):
    server = tutor.ThreadingHTTPServer(("127.0.0.1", 8765), tutor.Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with sync_playwright() as p:
            executable = os.environ.get("CHROMIUM_PATH")
            browser = p.chromium.launch(headless=True, **({"executable_path": executable} if executable else {}))
            page = browser.new_page(viewport={"width": 1360, "height": 1000}, device_scale_factor=1, locale="ru-RU")
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto("http://127.0.0.1:8765/")
            page.locator("#question").wait_for()
            shot(page, "01-home.png")

            ask(page, "Объясни, как складывать дроби с разными знаменателями.")
            assert "общему знаменателю" in page.locator(".message.assistant").last.inner_text()
            shot(page, "02-school.png")

            page.locator("#new").click()
            page.locator("#program").click()
            page.locator("#task").select_option(label="Разбери ошибку")
            page.locator("#editor").fill("for i in range(5)\n    print(i)")
            page.locator("#question").fill("Почему программа не работает?")
            page.locator("#addCode").click()
            ask(page)
            assert "двоеточия" in page.locator(".message.assistant").last.inner_text()
            shot(page, "03-programming.png")

            page.locator("#new").click()
            page.locator("#school").click()
            page.locator("#pdf").set_input_files({"name":"Русский язык — учебный пример.pdf", "mimeType":"application/pdf", "buffer":b"%PDF-1.4\n% synthetic demo"})
            page.locator("#books button").first.wait_for()
            page.locator("#photo").set_input_files({"name":"Задание.png","mimeType":"image/png","buffer":base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII=")})
            page.wait_for_function("document.querySelector('#question').value.includes('существительные')")
            shot(page, "04-textbooks-photo.png")
            ask(page, "Что такое имя существительное? Объясни по учебнику.")
            assert "самостоятельная часть речи" in page.locator(".message.assistant").last.inner_text()
            shot(page, "05-textbook-answer.png")

            page.reload()
            assert page.locator("#chats button").count() == 3
            assert page.locator("#books button").count() == 1
            assert not errors, errors
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
