"""Local static VOD CLI. Network writes require an explicit deploy --apply."""
import argparse
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys

from media_build import config, key, plan, read, require, safe, source
from site_package import ARCHIVE, DIST, activate, files, inspect, limits, package

ROOT = Path(__file__).resolve().parents[1]


def run(args, execute=True):
    print(">", subprocess.list2cmdline(list(map(str,args))), flush=True)
    if execute:
        subprocess.run(args,check=True)


def wrangler(arguments):
    from media_build import WORK, write
    cfg=read(DIST/"wrangler.jsonc")
    cfg["main"]=(DIST/"range.js").resolve().as_posix()
    cfg["assets"]["directory"]=(DIST/"workers").resolve().as_posix()
    private=WORK/"cli"/"wrangler.jsonc"
    write(private,cfg)
    npx=shutil.which("npx.cmd" if os.name=="nt" else "npx")
    require(npx,"Install Node with npx")
    run([npx,"--yes","wrangler@4.173.1",*arguments,"--config",private])


def deploy(a):
    target=a.target
    require(not a.apply or not a.dry_run,"Conflicting flags")
    release=read(DIST/".release.json")
    require(release and key(read(ARCHIVE/safe(release)/"manifest.json"))[:16]==release,"Unknown release")
    current=files(DIST)
    current.pop(".release.json")
    require(current==read(ARCHIVE/release/"manifest.json"),"Package modified")
    for t in ["workers","pages"]:
        limits(DIST/t,t)
    if target=="local":
        print("Preview with video.py preview")
    elif target=="github-pages":
        require(not a.apply,"Publish dist/pages with the manual Pages workflow, not a git push")
        print("Pages artifact:",DIST/"pages",release)
    elif target=="cloudflare-workers":
        cmd=["deploy"]
        if not a.apply:
            cmd+=["--dry-run","--outdir",".video/wrangler-out"]
        wrangler(cmd)
    else:
        import re
        require(a.remote and re.fullmatch(r"[\w-]+:[\w.-]+(?:/[\w.-]+)*",a.remote)
                and ".." not in a.remote,"Provide --remote alias:existing-bucket/prefix")
        entry=(DIST/"workers/index.html").read_text("utf8")
        version=safe(re.search('data-playlist="media/([^/]+)/',entry)[1])
        src=DIST/"pages/media"/version
        dst=a.remote+"/media/"+version
        run(["rclone","copy",src,dst,"--immutable","--checksum","--retries","3",
             "--s3-no-check-bucket"]+([] if a.apply else ["--dry-run"]),a.apply or bool(shutil.which("rclone")))
        run(["rclone","check",src,dst,"--one-way","--download"],a.apply)


def main():
    os.chdir(ROOT)
    require(__debug__, "Disable Python optimization for validation")
    cli=argparse.ArgumentParser(description=__doc__)
    commands=cli.add_subparsers(required=True,dest="cmd")
    for name in ("doctor","inspect","quality","verify","selftest"):
        commands.add_parser(name)
    for name in ("plan","build"):
        p=commands.add_parser(name)
        p.add_argument("--film")
        p.add_argument("--part",choices=["480","540","720","cover","preview"])
        p.add_argument("--force",action="store_true")
        p.add_argument("--dry-run",action="store_true")
    p=commands.add_parser("package")
    p.add_argument("--previous")
    p.add_argument("--baseline",action="store_true")
    p.add_argument("--media-base",default="")
    p=commands.add_parser("preview")
    p.add_argument("--baseline",action="store_true")
    p.add_argument("--workers",action="store_true")
    p=commands.add_parser("rollback")
    p.add_argument("release")
    p=commands.add_parser("deploy")
    p.add_argument("target",choices=["local","github-pages","cloudflare-workers","cloudflare-r2"])
    p.add_argument("--remote")
    p.add_argument("--apply",action="store_true")
    p.add_argument("--dry-run",action="store_true")
    for name in ("bench","test"):
        p=commands.add_parser(name)
        p.add_argument("--browser",default="chrome",choices=["chrome","msedge"])
        p.add_argument("--url",default="http://127.0.0.1:8765/")
        if name=="bench":
            p.add_argument("--profile",choices=["normal","slow","wave"],default="normal")
            p.add_argument("--warm",action="store_true")
    a=cli.parse_args()
    if a.cmd=="doctor":
        print("Python",sys.version.split()[0])
        for tool in ("ffmpeg","ffprobe","uv","node","npx","rclone","curl"):
            print(tool,bool(shutil.which(tool)))
        for module in ("playwright","RangeHTTPServer"):
            print(module, bool(importlib.util.find_spec(module)))
        for v in config()["films"]:
            print(v["id"],"verified" if source(v) else "no local master")
    elif a.cmd=="inspect":
        inspect()
    elif a.cmd in ("plan","build"):
        plan(a,a.cmd=="build")
    elif a.cmd=="package":
        package(a.previous,a.baseline,base=a.media_base)
    elif a.cmd=="verify":
        package(verify=True)
    elif a.cmd=="deploy":
        deploy(a)
    elif a.cmd=="rollback":
        activate(a.release)
    elif a.cmd=="selftest":
        for test in ["test_build","test_release"]:
            run([sys.executable,f"scripts/{test}.py"])
    elif a.cmd=="preview" and a.workers:
        wrangler(["dev","--local","--port","8787"])
    elif a.cmd=="preview":
        run([sys.executable,"scripts/serve.py","--baseline" if a.baseline else "--package"])
    elif a.cmd=="quality":
        run([sys.executable,"scripts/quality.py",*[source(v,True) for v in config()["films"]]])
    elif a.cmd=="bench":
        run([sys.executable,"scripts/bench.py",a.url,a.browser,a.profile]+(["--warm"] if a.warm else []))
    else:
        os.environ["SITE_URL"]=a.url
        for test in ["check_playback","check_chapters","check_match"]:
            run([sys.executable,f"scripts/{test}.py",a.browser])


if __name__=="__main__":
    main()
