"""Fail actual TS requests after a good first frame, then verify MP4 seek recovery."""
import os
import sys
from playwright.sync_api import sync_playwright
from encode_v3 import catalog

url=os.environ.get("SITE_URL","http://127.0.0.1:8765/")
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel=sys.argv[1])
    for i,film in enumerate(catalog()["films"]):
        p=browser.new_page()
        p.set_default_timeout(65000)
        failures=[]
        def fail(route):
            failures.append(route.request.url)
            route.fulfill(status=503)
        p.goto(url)
        p.locator(f'[data-watch="{i}"]').first.click()
        p.wait_for_function("""()=>{window.v=document.querySelector('.player:not([hidden]) video');
            return v.currentTime>.1 && !v.paused && !v.currentSrc.includes('.mp4')}""")
        # Switching media playlists discards buffered data even for the short edit.
        p.evaluate("v.currentTime=v.duration*.68")
        p.wait_for_function("!v.seeking && v.currentTime>v.duration*.67")
        p.route("**/*.ts",fail)
        p.select_option("select","480")
        p.wait_for_function("v.currentSrc.includes('.mp4') && !v.paused && !v.seeking && v.currentTime>v.duration*.66")
        assert failures and p.evaluate("videojs.getAllPlayers().length===1")
        print(film["id"],len(failures),"failed segments, MP4 OK",flush=True)
        p.close()
    browser.close()
