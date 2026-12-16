"""Loopback only. Use --baseline to serve the original index and stylesheet."""
import http.server
import subprocess
import sys
from functools import partial
from urllib.parse import urlsplit
from io import BytesIO

from RangeHTTPServer import RangeRequestHandler

baseline = "--baseline" in sys.argv
port = 8766 if baseline else 8765


class Site(RangeRequestHandler):
    def end_headers(self):
        if self.path.startswith(("/vendor/", "/media/abr-")):
            self.send_header("Cache-Control","public, max-age=3600")
        super().end_headers()

    extensions_map = {**RangeRequestHandler.extensions_map,
                      ".ts": "video/mp2t", ".m3u8": "application/vnd.apple.mpegurl"}

    def send_head(self):
        path = urlsplit(self.path).path
        if path == "/":
            path = "/index.html"
        if not (path.startswith(("/media/", "/vendor/")) or
                path.count("/") == 1 and path.endswith((".jpg", ".mp4", "index.html"))):
            self.send_error(404)
            return None
        if "%" in path or "\\" in path or ".." in path:
            self.send_error(404)
            return None
        if not baseline or path not in ("/index.html", "/media/portfolio.css"):
            return super().send_head()
        self.range = None
        body = subprocess.check_output(["git","show","758989a:"+path[1:]])
        self.send_response(200)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        return BytesIO(body)


if __name__ == "__main__":
    handler = partial(Site,directory="dist/pages") if "--package" in sys.argv else Site
    http.server.ThreadingHTTPServer(("127.0.0.1",port), handler).serve_forever()
