"""Check MP4 bytes on loopback Wrangler. Pass the URL and block size in MiB."""
import hashlib
import http.client
import json
import statistics
import sys
import time
from urllib.parse import urlsplit
from media_build import config, public, sha

url=urlsplit(sys.argv[1])
unit=int(sys.argv[2])*1024**2
assert url.hostname in ("localhost","127.0.0.1")
for film in config()["films"]:
    path=public(film["mp4"])
    size=path.stat().st_size
    digest=sha(path)
    etag='"'+digest+'"'
    def request(spec=None, condition=None, head=False, cancel=False):
        c=http.client.HTTPConnection(url.hostname,url.port,timeout=30)
        headers={}
        if spec:
            headers["Range"]="bytes="+spec
        if condition:
            headers["If-Range"]=condition
        start=time.perf_counter()
        c.request("HEAD" if head else "GET","/"+film["mp4"],headers=headers)
        r=c.getresponse()
        assert r.getheader("ETag")==etag and r.getheader("Accept-Ranges")=="bytes"
        assert r.getheader("Content-Type")=="video/mp4"
        first=r.read(1)
        ttfb=(time.perf_counter()-start)*1000
        if cancel:
            r.close()
            c.close()
            return
        if spec==f"{size}-":
            assert r.status==416 and r.getheader("Content-Range")==f"bytes */{size}"
        elif head:
            assert r.status==200 and not first and int(r.getheader("Content-Length"))==size
        else:
            low,high=0,size-1
            if spec and condition in (None,etag):
                a,b=spec.split("-")
                low=int(a) if a else size-int(b)
                high=min(size-1,int(b)) if a and b else size-1
                assert r.status==206 and r.getheader("Content-Range")==f"bytes {low}-{high}/{size}"
            else:
                assert r.status==200
            assert int(r.getheader("Content-Length"))==high-low+1
            got=hashlib.sha256(first)
            while piece:=r.read(65536):
                got.update(piece)
            if high-low+1==size:
                assert got.hexdigest()==digest
            else:
                with path.open("rb") as fp:
                    fp.seek(low)
                    assert got.digest()==hashlib.sha256(fp.read(high-low+1)).digest()
        c.close()
        return round(ttfb,2),round(1000*(time.perf_counter()-start),2)
    request(head=True)
    full=request()
    request("0-0")
    request("0-")
    request("-513")
    request(f"{unit-256}-{unit*2+255}")
    request(f"{size}-")
    request("123-456",etag)
    request("123-456",'"stale"')
    request("0-",cancel=True)
    # Three fixed 512 KiB reads near the middle, end and beginning.
    offsets=[12345678,17654321,942000]
    samples=[request(f"{x}-{x+524287}") for x in offsets]
    print(json.dumps(dict(film=film["id"],mib=unit>>20,blocks=(size+unit-1)//unit,
        full_ms=full[1],ttfb_ms=[s[0] for s in samples],seek_ms=[s[1] for s in samples],
        calls=[(x+524287)//unit-x//unit+1 for x in offsets],sha256=digest)),flush=True)
