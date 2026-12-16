"""Export preverified committed inputs in clean Linux CI. No private masters or encoding."""
import json
from pathlib import Path
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor

from media_build import config, public, require, resolve, PARTS
from site_package import VENDOR, render, worker, limits, files, key


def export(target):
    require(target in ("pages","workers"),"Unknown host")
    data=config()
    require(data["release"]=="abr-v3","Register a verified release before changing production")
    stage=Path(".video/host")/target
    root=stage/target
    require(not stage.exists(),"Use a clean CI checkout or move the previous export first")
    root.mkdir(parents=True)
    inputs=set(map(Path,VENDOR+["media/player.js","media/portfolio.css"]))
    # Keep only the previous live playlist closure through the cache transition.
    def include(path):
        path=path.resolve().relative_to(Path.cwd())
        if path in inputs:
            return
        require(path.parts[0]=="media" and path.suffix in (".ts",".m3u8"), str(path))
        inputs.add(path)
        if path.suffix==".m3u8":
            for line in path.read_text("utf8").splitlines():
                if line and not line.startswith("#"):
                    include(path.parent/line)
    for v in data["films"]:
        for part in PARTS:
            ref=resolve(data,v,part)
            require(ref and not ref.is_relative_to(".video"),"Unregistered input "+v["id"])
        inputs.add(public(v["poster"]))
        if target=="pages":
            inputs.add(public(v["mp4"]))
        for version in ("abr-v3","abr-v2"):
            include(Path("media")/version/v["id"]/"index.m3u8")
        inputs.add(Path("media/abr-v3")/v["id"]/v["preview"])
    def copy(src):
        dest=root/src
        dest.parent.mkdir(parents=True,exist_ok=True)
        if src.suffix in (".js",".css",".m3u8") or src.name=="LICENSE":
            dest.write_bytes(src.read_bytes().replace(b"\r\n",b"\n"))
        else:
            shutil.copyfile(src,dest)
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(copy,sorted(inputs)))
    (root/"index.html").write_text(render(data),"utf8",newline="\n")
    if target=="workers":
        worker(stage,data,data["worker_chunk_mib"]*1024**2,source_root=Path.cwd())
        cfg=json.loads((stage/"wrangler.jsonc").read_text("utf8"))
        live=json.loads(Path("wrangler.jsonc").read_text("utf8"))
        require(cfg["assets"]["run_worker_first"]==live["assets"]["run_worker_first"],"Update route list")
        for name in ("workers/_headers","range.js"):
            copy_path=stage/name
            copy_path.write_bytes(copy_path.read_bytes().replace(b"\r\n",b"\n"))
    else:
        (root/".nojekyll").touch()
    limits(root,target)
    digest=key(files(root))
    print(target,digest)
    if sys.argv[2:]==["--measure"]:
        return
    lock=json.loads(Path("host-lock.json").read_text("utf8"))
    require(lock[target]==digest,"Export differs from reviewed site")


if __name__=="__main__":
    export(sys.argv[1])
