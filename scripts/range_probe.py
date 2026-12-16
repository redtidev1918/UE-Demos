"""Read-only HTTP probes. Stream response hashes without keeping whole movies."""
import concurrent.futures
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.parse import urljoin

HEADERS = "content-range accept-ranges content-length content-type cache-control etag cf-cache-status x-cache access-control-allow-origin".split()


def sha(path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest()


def check(job):
    base, path, root = job
    local = root / path.split("?")[0]
    expected = sha(local)
    is_movie = path.endswith(".mp4") or ".mp4?" in path
    if is_movie:
        with local.open("rb") as fp:
            fp.seek(1000)
            part = hashlib.sha256(fp.read(1024)).hexdigest()
    with tempfile.TemporaryDirectory() as work:
        temp = Path(work)
        for i in range(2 if is_movie else 1):
            args = ["curl", "-sS", "--max-time", "120", "--retry", "2",
                    "--retry-all-errors", "-H", "Accept-Encoding: identity",
                    "-H", "Origin: https://redtidev1918.github.io",
                    "-D", "headers", "-o", "body", "-w", "%{http_code}"]
            if is_movie:
                args.extend(["--range", "1000-2023"])
            url = urljoin(base, path)
            p = subprocess.run(args+[url], cwd=work, capture_output=True, text=True, errors="replace")
            headers = {}
            for line in (temp/"headers").read_text("latin1").splitlines():
                if line.startswith("HTTP/"):
                    headers.clear()
                key, _, value = line.partition(":")
                if key.lower() in HEADERS:
                    headers[key.lower()] = value.strip()
            body = temp/"body"
            digest = sha(body) if body.exists() and not p.returncode else None
            print(json.dumps(dict(url=url, attempt=i+1, code=p.stdout[-3:], headers=headers,
                                  error=p.returncode, size=body.stat().st_size if body.exists() else 0,
                                  sha256=digest, full=digest == expected,
                                  partial=is_movie and digest == part)), flush=True)


if __name__ == "__main__":
    root = Path(sys.argv[1]).resolve()
    sources = json.loads(Path("videos.json").read_text("utf8"))["films"]
    paths = [v["mp4"] for v in sources] + sys.argv[3:]
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        list(pool.map(check, [(sys.argv[2], path, root) for path in paths]))
