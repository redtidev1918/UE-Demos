"""Content-addressed, single-job media builds. No writes under published media/."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from encode_v3 import catalog, encode
from check_media import check, probe

WORK = Path(".video")
PARTS = ("720", "540", "480", "preview", "cover")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def read(path, default=None):
    return json.loads(path.read_text("utf8")) if path.exists() else default


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2)+"\n", "utf8", newline="\n")
    tmp.replace(path)


def sha(path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest()


def key(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def safe(name):
    require(re.fullmatch(r"[a-z0-9][a-z0-9_-]*", name), f"Invalid ID {name}")
    return name


def public(name):
    path = Path(name.split("?")[0])
    require(not path.is_absolute() and ":" not in name and "\\" not in name and
            all(not part.startswith(".") for part in path.parts) and
            path.resolve().is_relative_to(Path.cwd()), f"Unsafe asset {name}")
    return path


def config():
    data = read(Path("videos.json"))
    safe(data["release"])
    require(data["format"] == "h264-aac-ts" and data["segment"] == 2, "Unsupported format")
    seen = set()
    for v in data["films"]:
        name = safe(v["id"])
        require(name not in seen and list(v["levels"]) == list(PARTS[:3]), name)
        seen.add(name)
        require(v["height"] >= 720 and v["width"]*9 == v["height"]*16 and
                v["fps"] in (30,60) and 0 < v["duration"] <= 64*v["step"], name)
        require(all(0 <= x < v["duration"] for x in [*v["chapters"],v["cover_at"]]), name)
        require(v["preview"] == "preview.jpg" and public(v["poster"]).suffix==".jpg" and
                public(v["mp4"]).suffix==".mp4", name)
    return data


def source(v, required=False):
    local = read(Path("videos.local.json"), {})
    if v["id"] not in local and not required:
        return None
    path = Path(local[v["id"]]).resolve()
    require(sha(path)==v["sha256"], v["id"]+" master SHA-256 mismatch")
    s = probe(path, "-show_streams", "-show_format")
    track = next(t for t in s["streams"] if t["codec_type"]=="video")
    require((track["width"],track["height"],track["r_frame_rate"]) ==
            (v["width"],v["height"],f'{v["fps"]}/1') and
            abs(float(s["format"]["duration"])-v["duration"]) < .1, "Master metadata mismatch")
    return path


def fingerprint(data, v, part):
    settings = {k:v[k] for k in ("sha256","fps","duration","width","height")}
    settings["part"] = part
    settings["setting"] = (v["levels"].get(part) if part.isdigit() else
                           v["step"] if part=="preview" else v["cover_at"])
    script = Path(__file__).with_name("encode_v3.py").read_text("utf8")
    return key([settings, data["format"], data["segment"], data["ffmpeg"],script])


def inventory(folder, part):
    if part.isdigit():
        paths = sorted(folder.glob(part+"-*.ts")) + [folder/(part+".m3u8")]
        master = (folder/"index.m3u8").read_text("utf8").splitlines()
        tag = master[master.index(part+".m3u8")-1]
        require(len(paths)>1 and tag.startswith("#EXT-X-STREAM-INF:"), part)
    else:
        paths, tag = [folder/(part+".jpg")], ""
    return key([tag, [(p.name,sha(p)) for p in paths]])


def resolve(data, v, part):
    sig = fingerprint(data,v,part)
    cached = WORK/"cache"/sig
    if cached.is_dir():
        digest = read(cached/"digest.json")
        require(digest == inventory(cached,part), f"Bad cache {cached}")
        return cached
    old = read(Path("abr-v3.lock.json")).get(v["id"], {}).get(part)
    if not old or sig != old["key"]:
        return None
    folder = Path("media/abr-v3") / v["id"]
    if part == "cover":
        path = public(v["poster"])
        require(sha(path)==old["sha"], f"Poster changed {path}")
        return path
    require(inventory(folder,part)==old["sha"], f"Published asset changed {folder}/{part}")
    return folder


def plan(args, build=False):
    data = config()
    require(not args.film or args.film in {v["id"] for v in data["films"]}, "Unknown film")
    for v in data["films"]:
        if args.film and v["id"] != args.film:
            continue
        src = source(v)
        for part in ([args.part] if args.part else PARTS):
            current = resolve(data,v,part)
            todo = not current or args.force
            print(v["id"],part,"BUILD" if todo else "REUSE", "source verified" if src else "manifest only")
            if not (build and todo and not args.dry_run):
                continue
            require(src, "Set the master in videos.local.json")
            require(data["release"] != "abr-v3", "Choose a new release ID before rebuilding")
            version = subprocess.check_output(["ffmpeg","-version"]).split()[2].decode()
            require(version == data["ffmpeg"], "Update the FFmpeg version in videos.json")
            require(shutil.disk_usage(".").free > 1024**3 + v["duration"]*max(v["levels"].values())*160,
                    "Insufficient temporary space")
            cache = WORK/"cache"
            cache.mkdir(parents=True, exist_ok=True)
            dest = cache/fingerprint(data,v,part)
            with tempfile.TemporaryDirectory(dir=cache) as tmp:
                result = Path(tmp)/"result"
                encode(result,src,v["fps"],v["duration"],tuple(v["levels"].values()),
                       v["step"],part,v["cover_at"])
                checksum = inventory(result,part)
                write(result/"digest.json",checksum)
                if dest.exists():
                    require(inventory(dest,part)==checksum,"Non-reproducible output. Change build configuration.")
                else:
                    result.rename(dest)


def assemble(data,v,root):
    folder = root/"media"/data["release"]/v["id"]
    folder.mkdir(parents=True)
    tags = ["#EXTM3U","#EXT-X-VERSION:6"]
    for part in PARTS:
        src = resolve(data,v,part)
        require(src, f"Run build for {v['id']} {part}")
        if part == "cover" and src.is_file():
            poster = public(v["poster"])
            (root/poster).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(src,root/poster)
        elif part.isdigit():
            master = (src/"index.m3u8").read_text("utf8").splitlines()
            name = part+".m3u8"
            tags.extend([master[master.index(name)-1],name,""])
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(6) as pool:
                list(pool.map(lambda f:shutil.copyfile(f,folder/f.name),[src/name,*src.glob(part+"-*.ts")]))
        else:
            target = folder/(part+".jpg")
            shutil.copyfile(src/target.name,target)
            if part=="cover":
                v["poster"] = target.relative_to(root).as_posix()
    (folder/"index.m3u8").write_bytes("\n".join(tags).encode())
    check(folder,v)
    mp4 = public(v["mp4"])
    require(mp4.is_file(),str(mp4))
    with mp4.open("rb") as file:
        while True:
            header = file.read(8)
            length = int.from_bytes(header[:4],"big")
            require(length>=8 and header[4:]!=b"mdat", f"Not faststart: {mp4}")
            if header[4:]==b"moov":
                break
            file.seek(length-8,1)
    require(abs(float(probe(mp4,"-show_format")["format"]["duration"])-v["duration"])<.2,
            f"Fallback duration mismatch {mp4}")
    (root/mp4).parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(mp4,root/mp4)
