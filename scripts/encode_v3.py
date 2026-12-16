"""Run from repository root. Pass a fresh directory and the four matching masters."""
from pathlib import Path
import subprocess
import sys
import json

# name, fps, duration, maximum video kbps (720, 540, 480), preview step
def catalog():
    return json.loads((Path(__file__).resolve().parents[1]/"videos.json").read_text("utf8"))


films = [(v["id"], v["fps"], v["duration"], tuple(v["levels"].values()), v["step"])
         for v in catalog()["films"]]


def encode(out, source, fps, seconds, peaks, step, only=None, cover_at=0):
    out.mkdir()
    base = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-threads", "4",
            "-filter_threads", "2", "-i", source]
    if only == "cover":
        subprocess.run(base + ["-ss", str(cover_at), "-frames:v", "1", "-q:v", "3",
                               str(out/"cover.jpg")], check=True)
        return
    if only in (None, "preview"):
        if seconds > 64 * step:
            raise ValueError("Increase preview step to fit 64 frames")
        subprocess.run(base + ["-vf", f"fps=1/{step}:round=up,scale=160:90,tile=8x8",
                               "-frames:v", "1", "-q:v", "5", str(out/"preview.jpg")], check=True)
        if only:
            return
    args = []
    streams = []
    for slot, (height, peak) in enumerate(zip((720, 540, 480), peaks)):
        if only and str(height) != only:
            continue
        i = len(streams)
        streams.append(f"v:{i},a:{i},name:{height}")
        v = f":v:{i}"
        args += ["-map", "0:v:0", "-map", "0:a:0",
                 "-filter"+v, f"fps={fps},scale=-2:{height}:flags=lanczos",
                 "-g"+v, str(fps*2), "-crf"+v, str((18, 21, 24)[slot]),
                 "-maxrate"+v, f"{peak}k", "-bufsize"+v, f"{peak}k"]
    subprocess.run(base + args + [
        "-t", str(seconds), "-c:v", "libx264", "-preset", "veryfast", "-threads:v", "3",
        "-pix_fmt", "yuv420p", "-sc_threshold", "0", "-c:a", "aac", "-b:a", "96k",
        "-ar", "48000", "-ac", "2", "-f", "hls", "-hls_time", "2",
        "-hls_playlist_type", "vod", "-hls_flags", "independent_segments",
        "-var_stream_map", " ".join(streams),
        "-master_pl_name", "index.m3u8", "-hls_segment_filename", str(out/"%v-%03d.ts"),
        str(out/"%v.m3u8")], check=True)
    master = out / "index.m3u8"
    master.write_bytes(master.read_bytes().rstrip() + b"\n")



if __name__ == "__main__":
    root, *sources = sys.argv[1:]
    if len(sources) != len(films):
        sys.exit("Expected output folder followed by hex, windborne, highlight, full")
    Path(root).mkdir()
    for (name, *params), source in zip(films, sources):
        print(name, flush=True)
        encode(Path(root)/name, source, *params)
