"""Small integration fixture. No changes to the source tree or release cache."""
from pathlib import Path
import os
import shutil
import tempfile
from argparse import Namespace
from media_build import config, fingerprint, inventory, plan, resolve, write

v3=config()
root = Path.cwd()
v=v3["films"][2]
assert v["id"]=="highlight"
v3["films"]=[v]
v3["release"]="fixture"
args=Namespace(film=v["id"],force=False,dry_run=False,part="480")
with tempfile.TemporaryDirectory(prefix="视频 & 播放 ") as tmp:
    try:
        os.chdir(tmp)
        source=Path("中文 片段 & 1.mp4")
        shutil.copyfile(root/v["source"],source)
        write(Path("videos.local.json"),{v["id"]:str(source.resolve())})
        write(Path("abr-v3.lock.json"),{})
        write(Path("videos.json"),v3)
        plan(args,True)
        result=resolve(v3,v,"480")
        assert result and len(list(result.glob("*.ts")))==13
        (result.parent/"interrupted").mkdir()
        before=(result/"480.m3u8").stat().st_mtime_ns
        plan(args,True)
        assert before==(result/"480.m3u8").stat().st_mtime_ns
        other=fingerprint(v3,v,"720")
        v["levels"]["480"]+=1
        assert resolve(v3,v,"480") is None and fingerprint(v3,v,"720")==other
        v["levels"]["480"]-=1
        for part in ("preview","cover"):
            args.part=part
            plan(args,True)
            assert (resolve(v3,v,part)/(part+".jpg")).stat().st_size
        (result/"480-000.ts").write_bytes(b"broken")
        try:
            resolve(v3,v,"480")
        except ValueError:
            print("Corrupt cache rejected")
        else:
            raise AssertionError("Corrupt cache accepted")
    finally:
        os.chdir(root)
