"""Serve repo on loopback with RangeHTTPServer. Run python scripts/bench.py URL chrome normal."""
import json
import sys
from playwright.sync_api import sync_playwright
from encode_v3 import catalog

url, channel, profile = sys.argv[1:4]
warm = "--warm" in sys.argv
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel=channel)
    for i in range(len(catalog()["films"])):
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        cdp = page.context.new_cdp_session(page)
        cdp.send("Network.enable")
        sizes = []
        paths = []
        cdp.on("Network.dataReceived", lambda event: sizes.append(event["dataLength"]))
        page.on("request", lambda r: paths.append(r.url))

        def speed(mbps):
            cdp.send("Network.emulateNetworkConditions", dict(
                offline=False, latency=25 if mbps == 20 else 90,
                downloadThroughput=mbps * 125000, uploadThroughput=250000))

        speed(2 if profile == "slow" else 20)
        if warm:
            page.goto(url)
            page.locator('[data-watch]').first.hover()
            page.wait_for_function("window.videojs && videojs.options.languages['zh-cn']")
            page.wait_for_load_state("networkidle")
            sizes.clear()
            paths.clear()
        page.goto(url)
        page.wait_for_timeout(400)
        home = sum(sizes)
        assert not any(".mp4" in p or p.endswith((".ts", ".m3u8")) for p in paths)
        button = page.locator(f'[data-watch="{i}"]').first
        button.evaluate("""b => b.addEventListener('click', () => {
          const start = performance.now(), now = () => Math.round(performance.now()-start);
          const v = document.querySelectorAll('video')[b.dataset.watch];
          window.m = {frames: [], stalls: [], seek: null};
          let previous, waiting;
          function frame(t, info) {
            if (previous !== info.height) m.frames.push([now(), previous = info.height]);
            if (m.jump && Math.abs(info.mediaTime-m.target)<1 && !m.seek) m.seek=now()-m.jump;
            v.requestVideoFrameCallback(frame);
          }
          v.requestVideoFrameCallback(frame);
          v.onwaiting = () => { if(previous && !v.seeking && (!m.jump || m.seek)) waiting ??= now() };
          v.onplaying = () => { if(waiting) m.stalls.push(now()-waiting); waiting=null };
          window.jump = () => { m.jump=now(); m.target=v.duration*.72; v.currentTime=m.target };
        }, true)""")
        button.click()
        try:
            page.wait_for_function("window.m?.frames.length", timeout=20000)
            if profile == "wave":
                speed(1)
            page.wait_for_timeout(4000)
            page.evaluate("jump()")
            if profile == "wave":
                page.wait_for_timeout(1500)
                speed(20)
            page.wait_for_function("m.seek", timeout=20000)
            page.wait_for_timeout(3000)
        except Exception as error:
            print(str(error), file=sys.stderr)
        cached = page.evaluate("""performance.getEntriesByType('resource').filter(
            e=>e.name.includes('/vendor/') && e.transferSize===0 && e.decodedBodySize>0).length""")
        print(json.dumps(dict(browser=browser.version, channel=channel, profile=profile, warm=warm, cached=cached,
                              video=i, home=home, total=sum(sizes), metrics=page.evaluate("window.m"),
                              mp4=any(".mp4" in p for p in paths))), flush=True)
        page.close()
    browser.close()
