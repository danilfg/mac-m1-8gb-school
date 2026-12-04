from pathlib import Path
from playwright.sync_api import sync_playwright
import time
out=Path("docs/screenshots-v04")
out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True)
    for locale,filename in [("ru-RU","03-openwebui-ru.png"),("en-US","04-openwebui-en.png")]:
        page=browser.new_page(viewport={"width":1440,"height":960},locale=locale,device_scale_factor=1)
        page.add_init_script("localStorage.setItem('locale', "+repr(locale)+")")
        page.goto("http://127.0.0.1:8080/",wait_until="domcontentloaded",timeout=120000)
        page.locator("#chat-input, [contenteditable=true], textarea").first.wait_for(timeout=120000)
        page.wait_for_timeout(2000)
        page.screenshot(path=str(out/filename),full_page=True,animations="disabled")
        if locale=="ru-RU":
            field=page.locator("#chat-input, [contenteditable=true], textarea").first
            field.fill("Объясни цикл for в Python")
            field.press("Enter")
            page.get_by_text("Цикл повторяет блок кода",exact=False).first.wait_for(timeout=90000)
            page.screenshot(path=str(out/"05-openwebui-code.png"),full_page=True,animations="disabled")
        page.close()
    browser.close()
