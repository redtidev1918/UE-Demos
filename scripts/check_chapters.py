"""Run all six links on fresh pages so a prior playback cannot mask startup seeking."""
import os
import sys
from playwright.sync_api import sync_playwright
from encode_v3 import catalog

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel=sys.argv[1] if len(sys.argv)>1 else "chrome")
    chapters = [(i, t) for i, film in enumerate(catalog()["films"]) for t in film["chapters"]]
    for i, at in chapters * int(os.getenv("REPEAT", "1")):
        page = browser.new_page()
        page.goto(os.getenv("SITE_URL","http://127.0.0.1:8765/"))
        page.click(f'[data-watch="{i}"][data-start="{at}"]')
        page.wait_for_function("""at => {
            const v = document.querySelector('.player:not([hidden]) video');
            return !v.paused && !v.seeking && v.currentTime>at+.25 &&
                v.currentTime<at+4 && v.readyState>=2;
        }""", arg=at, timeout=10000)
        print(at, "OK", flush=True)
        page.close()
    browser.close()
