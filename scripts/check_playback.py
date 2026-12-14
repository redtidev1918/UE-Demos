"""Run against a local static server with Python Playwright and Chromium."""
import os
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


def check(browser, mode):
    page = browser.new_page()
    requests = []
    errors = []
    page.on("request", lambda r: requests.append(urlsplit(r.url).path))
    page.on("pageerror", lambda error: errors.append(str(error)))
    if mode == "fallback":
        page.route("**/*.m3u8", lambda route: route.fulfill(status=404))

    # Give the bandwidth estimator realistic transfer times on localhost.
    session = page.context.new_cdp_session(page)
    session.send("Network.enable")
    session.send("Network.emulateNetworkConditions", {
        "offline": False, "latency": 25,
        "downloadThroughput": 2_500_000, "uploadThroughput": 250_000,
    })
    page.goto(os.getenv("SITE_URL", "http://127.0.0.1:3000/"))
    assert not any(path.endswith((".ts", ".m3u8", ".mp4")) for path in requests)
    assert page.locator("video").count() == 4
    for i in range(4):
        page.locator(".tile").nth([1, 0, 2, 2][i]).click()
        button = page.locator(".full" if i == 3 else ".play")
        video = page.locator(".player video").nth(i).element_handle()
        stream = video.evaluate("v => new URL('.', new URL(v.dataset.playlist, document.baseURI)).pathname")
        start = len(requests)
        button.click()
        page.wait_for_function("v => v.currentTime > 0.2 && !v.paused", arg=video)
        if mode == "fallback":
            assert video.evaluate("v => v.currentSrc.includes('.mp4')")
        else:
            segments = [path for path in requests[start:] if path.startswith(stream) and path.endswith(".ts")]
            assert segments and not any(path.endswith(".mp4") for path in requests[start:])
            assert segments[0].endswith("360-000.ts")
            page.wait_for_function("v => v.videoWidth === 1280", arg=video)
        video.evaluate("v => v.currentTime = v.duration / 2")
        page.wait_for_function("v => !v.seeking && v.currentTime > v.duration / 2 && !v.paused", arg=video)
        assert page.evaluate("[...document.querySelectorAll('video')].filter(v => !v.paused).length") == 1
        assert not errors, errors
        page.keyboard.press("Escape")
        page.locator("#screen").wait_for(state="hidden")
        # Native dialog close events run after the dialog becomes hidden.
        page.wait_for_function("videojs.getAllPlayers().length === 0", timeout=3000)
        print(mode, i, "OK", flush=True)
    page.locator("#hexkingdom").click()
    page.locator(".play").first.click()
    page.wait_for_function('''() => {
        const video = document.querySelector(".player video");
        return !video.paused && !video.seeking && video.currentTime >= video.duration / 2;
    }''')
    assert page.evaluate("videojs.getAllPlayers().length") == 1
    assert not errors, errors
    print(mode, "resume OK", flush=True)
    page.close()


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    for mode in ("default", "fallback"):
        check(browser, mode)
    browser.close()
