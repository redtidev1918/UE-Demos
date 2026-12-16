"""Measure a 2s excerpt per clip against the corresponding master with FFmpeg libvmaf."""
from pathlib import Path
import subprocess
import sys
import tempfile
import json

for name, start, source in zip(("hex","windborne","highlight","full"),
                               (104,88,10,94), sys.argv[1:], strict=True):
    for version, height in [(1,720),(2,540),(3,480),(3,540),(3,720)]:
        segment = Path(f"media/abr-v{version}/{name}/{height}-{start//2:03d}.ts")
        with tempfile.TemporaryDirectory() as work:
            subprocess.run(["ffmpeg","-v","error","-i",segment.resolve(),"-ss",str(start),
                            "-t","2","-i",Path(source).resolve(),"-filter_complex",
                            "[0:v]scale=1280:720,setsar=1,setpts=PTS-STARTPTS[d];"
                            "[1:v]setpts=PTS-STARTPTS[r];"
                            "[d][r]libvmaf=n_threads=3:log_fmt=json:log_path=score.json",
                            "-an","-f","null","-"], cwd=work, check=True)
            report = json.loads((Path(work)/"score.json").read_text())
            print(name, start, version, height, len(report["frames"]),
                  round(report["pooled_metrics"]["vmaf"]["mean"],2), flush=True)
