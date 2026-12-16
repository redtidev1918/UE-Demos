"""Regression tests for the two RingCraft edits, keyboard, error recovery and narrow layout."""
import os
import sys
from playwright.sync_api import sync_playwright

url = os.getenv("SITE_URL", "http://127.0.0.1:8765/")
video = "document.querySelector('.player:not([hidden]) video')"


def check(browser, width):
    page = browser.new_page(viewport={"width": width, "height": 850})
    page.set_default_timeout(12000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url+"#ringcraft")
    assert page.locator(".project:visible").count() == 1

    def ready(test):
        page.wait_for_function(f"()=>{{const v={video};return !v.seeking && v.readyState>=2 && {test}}}")

    for moment in (3,11):
        page.click(f'[data-start="{moment}"]')
        ready(f"v.duration===26 && v.currentTime>={moment} && v.currentTime<{moment+2}")
        assert page.evaluate("document.querySelector('#screen').scrollWidth<=innerWidth")
        assert page.locator(".film-quality").is_visible()
        page.keyboard.press("Escape")
    page.click(".full")
    ready("v.duration>155 && v.currentTime>.1 && v.currentTime<3")
    page.keyboard.press("k")
    ready("v.paused")
    page.keyboard.press("ArrowRight")
    ready("v.currentTime>=5 && v.paused")
    page.keyboard.press("k")
    ready("!v.paused")
    # Simulate a fatal event after actual playback. Force the next HLS reload
    # to fail on the network so only the MP4 can restore playback.
    page.route("**/*.m3u8", lambda route: route.fulfill(status=503))
    page.evaluate("videojs.getAllPlayers()[0].error({code:2,message:'test network interruption'})")
    ready("v.currentSrc.includes('.mp4') && v.currentTime>=5 && !v.paused")
    assert page.evaluate("videojs.getAllPlayers().length===1")
    page.keyboard.press("Escape")
    page.reload()
    page.click(".full")
    ready("v.duration>155 && v.currentTime>=5 && !v.paused")
    page.keyboard.press("Escape")
    assert not errors, errors
    print(width, "OK", flush=True)
    page.close()


with sync_playwright() as pw:
    browser = pw.chromium.launch(channel=sys.argv[1] if len(sys.argv)>1 else "chrome")
    for width in (1366,320):
        check(browser, width)
    browser.close()
