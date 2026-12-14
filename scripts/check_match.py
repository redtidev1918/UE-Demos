"""Exercise RingCraft's two independent timelines against a running static site."""
import os
import shutil
from playwright.sync_api import sync_playwright

url = os.getenv("SITE_URL", "http://127.0.0.1:3000/")
times = [24, 30, 38, 62, 95, 142]


def check(browser, width):
    page = browser.new_page(viewport={"width": width, "height": 850}, reduced_motion="reduce")
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(url + "#ringcraft-full")
    assert page.locator("#chapters button:visible").count() == len(times)
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    for i, start in enumerate(times):
        page.locator("#chapters button").nth(i).click()
        assert "完整对局" in page.inner_text("#film-title")
        page.wait_for_function("""start => {
            const v = document.querySelector('.player:not([hidden]) video');
            return v.videoWidth && !v.seeking && !v.paused &&
              v.currentTime >= start && v.currentTime < start+5;
        }""", arg=start)
        page.locator(f"#timeline button:nth-child({i+1})[aria-current]").wait_for(timeout=5000)
        if i == 0:
            assert page.evaluate("document.querySelector('#screen').scrollWidth <= innerWidth")
            page.locator("#timeline button").last.click()
            page.wait_for_function("document.querySelector('.player:not([hidden]) video').currentTime>=142")
        page.keyboard.press("Escape")
        page.wait_for_function("videojs.getAllPlayers().length===0")
        if width < 500:
            break
    page.click("#inspect")
    assert page.locator("#chapters button:visible").count() == 3
    page.locator("#chapters button").nth(1).click()
    assert "精华" in page.inner_text("#film-title")
    assert not page.is_visible("#timeline")
    page.wait_for_function("""() => {
        const v = document.querySelector('.player:not([hidden]) video');
        return v.currentTime >= 10 && v.duration < 27;
    }""")
    assert not errors, errors
    page.close()
    print(width, "OK", flush=True)


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    for width in (1366, 320):
        check(browser, width)
    browser.close()
