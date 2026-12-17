"""Run against a local HTTP server with Range support, using Python Playwright."""
import os
import sys
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
from encode_v3 import catalog

URL = os.getenv("SITE_URL", "http://127.0.0.1:8765/")
VIDEO = "document.querySelector('.player:not([hidden]) video')"


def check(browser, mode):
    page = browser.new_page()
    page.set_default_timeout(16000)
    errors, requests = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: requests.append(urlsplit(r.url).path))
    if mode == "fallback":
        page.route("**/*.m3u8", lambda r: r.fulfill(status=404))
    if mode == "native":
        page.route("**/video.min.js", lambda r: r.abort())
    page.goto(URL)
    assert not any(p.endswith((".ts",".mp4",".m3u8")) for p in requests)

    def wait(expr):
        try:
            page.wait_for_function(f"() => {{const v={VIDEO}; return v && !v.seeking && ({expr})}}")
        except Exception:
            print(expr, page.evaluate(f"""()=>{{const v={VIDEO};return [
                v.currentTime,v.videoHeight,v.paused,v.readyState,v.error?.message,
                document.querySelector('.play-status').textContent]}}"""), errors, requests[-6:], flush=True)
            raise

    def close():
        page.keyboard.press("Escape")
        page.locator("#screen").wait_for(state="hidden")
        assert page.evaluate("!window.videojs || videojs.getAllPlayers().length===0")
        assert not errors, errors

    for i in range(len(catalog()["films"])):
        button = page.locator(f'[data-watch="{i}"]').first
        start = len(requests)
        button.click()
        wait("!v.paused && v.currentTime > .1 && v.videoHeight")
        if mode == "normal":
            assert not any(p.endswith(".mp4") for p in requests[start:])
            wait("v.videoHeight===720")
            # Move from the cover to the controls, even if the initial
            # cursor position coincides with the video centre.
            page.locator("video:visible").hover(position={"x":40,"y":40})
            page.locator("video:visible").hover(position={"x":80,"y":90})
            page.locator(".vjs-progress-holder").hover()
            page.locator(".seek-preview").wait_for(state="visible")
            assert page.locator(".seek-preview").evaluate("""async el => {
                const img = new Image();
                img.src = el.style.backgroundImage.slice(5,-2);
                await img.decode();
                return img.width===1280 && img.height===720;
            }""")
            page.evaluate(f"{VIDEO}.pause()")
            t = page.evaluate(f"{VIDEO}.currentTime")
            page.select_option("select", "480")
            wait(f"v.paused && v.videoHeight===480 && Math.abs(v.currentTime-{t})<.25")
            page.locator("video:visible").evaluate("v=>v.play()")
            page.select_option("select", "540")
            wait(f"!v.paused && v.videoHeight===540 && v.currentTime>={t}-.1")
            page.select_option("select", "720")
            wait("!v.paused && v.videoHeight===720")
        elif mode == "fallback":
            wait("v.currentSrc.includes('.mp4')")
        else:
            wait("v.controls && (v.currentSrc.includes('.mp4') || v.currentSrc.endsWith('.m3u8'))")
        page.evaluate(f"""()=>{{const v={VIDEO}; for(const x of [.7,.2,.85,.5]) v.currentTime=v.duration*x}}""")
        wait("!v.paused && v.currentTime>v.duration*.5 && v.currentTime<v.duration*.5+3")
        assert page.evaluate("[...document.querySelectorAll('video')].filter(v=>!v.paused).length===1")
        close()
        button.click()
        wait("v.currentTime>=v.duration*.5 && !v.paused && v.readyState>=2")
        if mode == "normal":
            assert page.input_value("select") == "720"
            page.select_option("select", "auto")
            wait("v.readyState>=2 && v.currentTime>=v.duration*.5")
        close()
        print(mode, i, "OK", flush=True)
    if mode == "normal":
        page.click('[data-start="105"]')
        wait("v.currentTime>=105 && v.currentTime<109 && !v.paused")
        page.evaluate(f"{VIDEO}.pause()")
        page.wait_for_function("document.querySelector('dialog a').href.includes('paused=1')")
        link = urlsplit(page.locator("dialog a").first.get_attribute("href"))
        assert link.fragment=="hexkingdom" and link.hostname=="114.55.249.249"
        assert page.locator("dialog a").count()==3
        for href in page.locator("dialog a").evaluate_all("links => links.map(a => a.href)"):
            assert urlsplit(href).query==link.query and urlsplit(href).fragment==link.fragment
        page.goto(URL.replace("127.0.0.1","localhost")+"?"+link.query+"#"+link.fragment)
        wait("v.paused && v.currentTime>=104.9 && v.currentTime<109 && v.readyState>=2")
        close()
        print("mirror OK",flush=True)
    page.close()


with sync_playwright() as pw:
    browser = pw.chromium.launch(channel=sys.argv[1] if len(sys.argv)>1 else "chrome")
    for mode in sys.argv[2:] or ["normal","fallback","native"]:
        check(browser, mode)
    browser.close()
