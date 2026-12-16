"""Exercise logical MP4 URLs on local Workers, independently of HLS."""
import json
import sys
from playwright.sync_api import sync_playwright
from media_build import config

with sync_playwright() as pw:
    browser=pw.chromium.launch(channel=sys.argv[1])
    for base in sys.argv[2:]:
        for film in config()["films"]:
            page=browser.new_page()
            page.set_default_timeout(20000)
            page.route(base+"fixture.html",lambda r:r.fulfill(
                content_type="text/html",body='<video muted playsinline controls></video>'))
            page.goto(base+"fixture.html")
            requests=[]
            page.on("request",lambda r:requests.append(r.headers.get("range")))
            page.evaluate("""src=>{
                window.v=document.querySelector("video");
                window.stalls=0;
                v.onwaiting=()=>{if(v.currentTime>0 && !v.seeking) stalls++};
                v.src=src;
                return v.play()
            }""",film["mp4"])
            page.wait_for_function("v.currentTime>=2")
            seeks=[]
            for ratio in [.85,.15,.62]:
                seeks.append(page.evaluate("""ratio=>new Promise(resolve=>{
                    const t=performance.now(), target=ratio*v.duration;
                    v.currentTime=target;
                    function frame(now,info) {
                        if(Math.abs(info.mediaTime-target)<.5) resolve(Math.round(performance.now()-t));
                        else v.requestVideoFrameCallback(frame);
                    }
                    v.requestVideoFrameCallback(frame);
                })""",ratio))
            print(json.dumps(dict(browser=sys.argv[1],site=base,film=film["id"],
                seeks=seeks,stalls=page.evaluate("stalls"),ranges=requests)),flush=True)
            page.close()
    browser.close()
