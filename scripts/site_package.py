"""Explicit static assets only. Archive each checked package before local activation."""
import html
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor

from media_build import WORK, assemble, config, key, public, read, require, safe, sha, write

DIST = Path("dist")
ARCHIVE = WORK/"releases"
VENDOR = ["vendor/bootstrap-icons/LICENSE"] + [
    "vendor/videojs/"+p for p in ("LICENSE","video.min.js","video-js.min.css","zh-CN.js")]


def files(root):
    paths = [p for p in sorted(root.rglob("*")) if p.is_file()]
    with ThreadPoolExecutor(6) as pool:
        return dict(zip((p.relative_to(root).as_posix() for p in paths),pool.map(sha,paths)))


def duplicate(src,dest,skip_mp4=False):
    paths = [p.relative_to(src) for p in src.rglob("*") if p.is_file() and not (skip_mp4 and p.suffix==".mp4")]
    for folder in {p.parent for p in paths}:
        (dest/folder).mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(lambda p:shutil.copyfile(src/p,dest/p),paths))


def size(root):
    return sum(p.stat().st_size for p in root.rglob("*") if p.is_file())


def limits(root, target):
    items = [p for p in root.rglob("*") if p.is_file()]
    sizes = [p.stat().st_size for p in items]
    total = sum(sizes)
    level = "HIGH" if total >= 900_000_000 else "WARN" if total >= 800_000_000 else "OK"
    print(target, total, "bytes", len(items), "files", "largest",max(sizes),level)
    if target=="pages":
        require(total<=1_000_000_000,"Pages exceeds 1 GB")
    else:
        require(max(sizes)<=25*1024**2 and len(items)<=20000,"Workers asset limit exceeded")


def inspect():
    entries = subprocess.check_output(["git","ls-tree","-rl","HEAD"]).splitlines()
    print("HEAD",sum(int(x.split()[3]) for x in entries))
    print("Git objects including packs and unreachable objects",size(Path(".git/objects")))
    for folder in sorted(Path("media").glob("abr-*")):
        print(folder,size(folder))
    data=config()
    for label, paths in [
        ("MP4",[public(v["mp4"]) for v in data["films"]]),
        ("posters",[public(v["poster"]) for v in data["films"]]),
        ("previews",list(Path("media/abr-v3").glob("*/preview.jpg"))),
        ("scripts and evidence",[Path(x) for x in subprocess.check_output(
            ["git","ls-files","scripts","docs"],text=True).splitlines()])]:
        print(label,sum(p.stat().st_size for p in set(paths)))
    for t in ["pages","workers"]:
        if (DIST/t).is_dir():
            limits(DIST/t,t)
    print("MP4 blocks",size(DIST/"workers/mp4-parts"))


def stamp(seconds):
    return "%02d:%02d" % divmod(round(seconds),60)


def render(data, base=""):
    source = Path("index.html").read_text("utf8")
    films = data["films"]
    require(len(re.findall(r'<video ',source))==len(films),"Update the static project cards first")
    for i,v in enumerate(films):
        playlist = f'media/{data["release"]}/{v["id"]}/index.m3u8'
        v["playlist"] = playlist
        def replace_panel(m):
            text = m.group()
            require(f'data-project="{v["project"]}"' in text,"Project order mismatch")
            for attr,val in {"poster":v["poster"],"data-mp4":v["mp4"],"data-step":v["step"],
                             "data-title":v["title"],"data-playlist":base+playlist}.items():
                text,n = re.subn(' '+attr+'="[^"]*"',lambda _:f' {attr}="{html.escape(str(val))}"',text)
                require(n==1,attr)
            return text
        panels = list(re.finditer(r'<div class="player"[^>]+>\s*<video [^>]+>',source))
        m = panels[i]
        source = source[:m.start()]+replace_panel(m)+source[m.end():]
        chapters = iter(v["chapters"])
        def chapter(_):
            at=next(chapters)
            return f'data-watch="{i}" data-start="{at}"><span>{stamp(at)}</span>'
        source,n = re.subn(f'data-watch="{i}" data-start="[0-9]+"><span>[^<]+</span>',chapter,source)
        require(n==len(v["chapters"]), "Chapter button count")
        cover = f'data-watch="{i}"[^>]*>\\s*<img src="[^"]*"'
        source = re.sub(cover,lambda m:m.group().split('src=')[0]+'src="'+html.escape(v["poster"])+'"',source)
        source = re.sub(f'(data-watch="{i}"[^>]*>\\s*<img [^>]+>\\s*<span class="duration">)[^<]+',
                        lambda m:m[1]+stamp(v["duration"]),source)
        source = re.sub(f'(class="play full" data-watch="{i}"[^>]*>完整版 )[0-9:]+',
                        lambda m:m[1]+stamp(v["duration"]),source)
    return source


def worker(stage,data,chunk_size=4*1024**2,source_root=None):
    root = stage/"workers"
    movies = {}
    for v in data["films"]:
        path = public(v["mp4"])
        file = (source_root or stage/'pages')/path
        digest = sha(file)
        movies["/"+path.as_posix()] = {"size":file.stat().st_size,"sha256":digest,"chunkSize":chunk_size}
        folder = root/"mp4-parts"/digest
        folder.mkdir(parents=True,exist_ok=True)
        with file.open("rb") as fp:
            i=0
            while chunk := fp.read(chunk_size):
                (folder/f"{i}.bin").write_bytes(chunk)
                i+=1
    write(stage/"movies.json",movies)
    shutil.copyfile("cloudflare/range.js",stage/"range.js")
    write(stage/"wrangler.jsonc",{
        "name":"ue-demos","main":"./range.js","compatibility_date":"2026-12-16",
        "assets":{"directory":"./workers","binding":"ASSETS","run_worker_first":list(movies)},
        "observability":{"enabled":True,"traces":{"enabled":True}}})
    headers = Path("_headers").read_text("utf8")
    pattern = "/media/"+data["release"]+"/*"
    if pattern not in headers:
        headers += "\n"+pattern+"\n  Cache-Control: public, max-age=31536000, immutable\n"
    (root/"_headers").write_text(headers + """
/index.html
  Cache-Control: public, max-age=0, must-revalidate
/mp4-parts/*
  Cache-Control: public, max-age=31536000, immutable
""","utf8")


def retain(root,previous,entry=None):
    # Follow only manifests referenced by an earlier page, including v2 -> v1.
    def copy(path):
        path=path.resolve()
        require(path.is_relative_to(previous.resolve()),"Playlist escaped archive")
        target=root/path.relative_to(previous.resolve())
        if target.exists():
            require(sha(target)==sha(path),f"Immutable collision {path}")
            return
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(path,target)
        if path.suffix==".m3u8":
            for name in path.read_text("utf8").splitlines():
                if name and not name.startswith("#"):
                    copy(path.parent/name)
    for name in re.findall('data-playlist="([^"]+)"',(entry or previous/"index.html").read_text("utf8")):
        copy(previous/public(name))


def validate_dist():
    marker=read(DIST/".release.json")
    require(marker and (ARCHIVE/safe(marker)/"manifest.json").is_file(),"Unmanaged dist")
    actual=files(DIST)
    actual.pop(".release.json")
    require(key(actual)[:16]==marker and actual==read(ARCHIVE/marker/"manifest.json"),
            "dist changed, move aside first")
    return marker


def recover():
    # The backup survives process termination between the two directory renames.
    backup=WORK/"switch-backup"
    if backup.exists():
        if not DIST.exists():
            backup.rename(DIST)
        else:
            validate_dist()
            marker=read(backup/".release.json")
            listing=files(backup)
            listing.pop(".release.json",None)
            require(marker and key(listing)[:16]==marker and
                    listing==read(ARCHIVE/safe(marker)/"manifest.json"),"Unmanaged backup")
            shutil.rmtree(backup)


def switch(new):
    old=WORK/"switch-backup"
    if DIST.exists():
        validate_dist()
        DIST.rename(old)
    try:
        new.rename(DIST)
    except BaseException:
        if old.exists() and not DIST.exists():
            old.rename(DIST)
        raise
    if old.exists():
        shutil.rmtree(old)


def activate(release):
    archive=ARCHIVE/safe(release)
    manifest=read(archive/"manifest.json")
    require(manifest and manifest==files(archive/"bundle") and key(manifest)[:16]==release,
            "Invalid archive")
    recover()
    if DIST.exists() and validate_dist()==release:
        print("Already active",release)
        return
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        new=Path(tmp)/"dist"
        duplicate(archive/"bundle",new)
        require(files(new)==manifest,"Restore failed")
        write(new/".release.json",release)
        switch(new)
    print("Local release",release)


def package(previous=None, baseline=False, verify=False, base=""):
    data=config()
    if base:
        parsed=urlparse(base)
        require(parsed.scheme=="https" and parsed.hostname and not
                (parsed.username or parsed.password or parsed.query or parsed.fragment), "HTTPS base only")
        base=base.rstrip("/")+"/"
    WORK.mkdir(exist_ok=True)
    require(shutil.disk_usage(WORK).free>5*1024**3,"Need 5 GiB free for staging")
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        stage=Path(tmp)/"bundle"
        pages=stage/"pages"
        pages.mkdir(parents=True)
        for name in VENDOR + ["media/portfolio.css"]:
            dest=pages/name
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(name,dest)
        if baseline:
            data["release"]="abr-v2"
            for name in ["index.html","media/portfolio.css"]:
                (pages/name).write_bytes(subprocess.check_output(["git","show","758989a:"+name]))
            # Resolve the original playlists against the existing untouched media.
            original=(pages/"index.html").read_text("utf8")
            data["films"]=[{"mp4":name} for name in re.findall('data-mp4="([^"]+)"',original)]
            for ref in re.findall('(?:data-mp4|poster)="([^"]+)"',original):
                name=public(ref)
                shutil.copyfile(name,pages/name)
            retain(pages,Path.cwd(),pages/"index.html")
        else:
            shutil.copyfile("media/player.js",pages/"media/player.js")
            for v in data["films"]:
                assemble(data,v,pages)
            (pages/"index.html").write_text(render(data,base),"utf8",newline="\n")
            if previous:
                retain(pages,ARCHIVE/safe(previous)/"bundle/pages")
        if verify:
            limits(pages,"pages")
            return
        duplicate(pages,stage/"workers",skip_mp4=True)
        if base:
            (stage/"workers/index.html").write_text(render(data),"utf8",newline="\n")
        chunk=data.get("worker_chunk_mib",4)
        require(chunk in (1,2,4,8),"Invalid worker_chunk_mib")
        worker(stage,data,chunk*1024**2)
        (pages/".nojekyll").touch()
        for t in ("pages","workers"):
            limits(stage/t,t)
        listing=files(stage)
        release=key(listing)[:16]
        archive=ARCHIVE/release
        immutable = {k:v for k,v in listing.items() if k.startswith("pages/media/abr-")}
        for existing in ARCHIVE.glob("*/manifest.json"):
            old=read(existing)
            for path in immutable.keys() & old.keys():
                require(immutable[path]==old[path],"Change release ID: "+path)
        if not archive.exists():
            write(Path(tmp)/"manifest.json",listing)
            archive.parent.mkdir(exist_ok=True,parents=True)
            Path(tmp).rename(archive)
        print("Archived",release)
    if not baseline:
        activate(release)
