"""Capture the actual Open WebUI against the isolated demo gateway."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import re

out = Path("docs/screenshots-v04")
out.mkdir(parents=True, exist_ok=True)
base = "http://127.0.0.1:8080"

def dismiss_release_notes(page):
    # The first visit opens a blocking release-notes dialog. Close it like a user.
    dialog = page.get_by_role("dialog", name=re.compile(r"Что нового|What's New|What’s New", re.I))
    try:
        dialog.wait_for(state="visible", timeout=8000)
    except Exception:
        if not dialog.is_visible():
            return
        raise
    print("Release notes dialog detected", flush=True)
    page.keyboard.press("Escape")
    if dialog.is_visible():
        close = dialog.get_by_role("button", name=re.compile(r"Закрыть|Close|Понятно|Got it|OK|Continue|Продолжить", re.I))
        if close.count():
            close.last.click()
        else:
            print("Dialog buttons:", dialog.get_by_role("button").all_inner_texts(), flush=True)
            page.keyboard.press("Escape")
    expect(dialog).to_be_hidden(timeout=10000)

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    for locale, filename in [("ru-RU", "03-openwebui-ru.png"), ("en-US", "04-openwebui-en.png")]:
        page = browser.new_page(viewport={"width": 1440, "height": 960}, locale=locale, device_scale_factor=1)
        page.add_init_script("localStorage.setItem('locale', " + repr(locale) + ")")
        page.on("pageerror", lambda error: print("Browser error:", error, flush=True))
        page.on("response", lambda r: print("HTTP", r.status, r.url, flush=True) if r.status >= 400 or "chat/completions" in r.url else None)
        try:
            page.goto(base + "/?models=studytutor", wait_until="domcontentloaded", timeout=120000)
            field = page.locator("#chat-input")
            expect(field).to_be_visible(timeout=120000)
            # Verify the authenticated Open WebUI model registry before interacting.
            token = page.evaluate("localStorage.getItem('token')")
            headers = {"Authorization": "Bearer " + token} if token else {}
            models = page.request.get(base + "/api/models", headers=headers)
            assert models.ok, f"Model registry failed: {models.status} {models.text()}"
            registry = models.json()
            assert any(m["id"] == "studytutor" for m in registry.get("data", [])), f"Demo model not visible: {registry}"
            dismiss_release_notes(page)
            page.wait_for_timeout(500)
            page.screenshot(path=str(out / filename), full_page=True, animations="disabled")
            if locale == "ru-RU":
                field.click()
                field.fill("Объясни цикл for в Python")
                send = page.locator("#send-message-button")
                expect(send).to_be_visible(timeout=15000)
                expect(send).to_be_enabled(timeout=15000)
                with page.expect_response(lambda r: "/api/chat/completions" in r.url and r.request.method == "POST", timeout=30000) as submitted:
                    send.click()
                response = submitted.value
                assert response.ok, f"Chat request failed: {response.status} {response.text()}"
                expect(page.get_by_text("Цикл повторяет блок кода", exact=False).first).to_be_visible(timeout=45000)
                page.screenshot(path=str(out / "05-openwebui-code.png"), full_page=True, animations="disabled")
        except Exception:
            page.screenshot(path=str(out / ("debug-" + locale + ".png")), full_page=True)
            print("Visible page:", page.locator("body").inner_text()[:5000], flush=True)
            raise
        finally:
            page.close()
    browser.close()
