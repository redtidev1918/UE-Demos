"""Run from repository root. Pass a fresh directory and the four matching masters."""
from pathlib import Path
import subprocess
import sys

# name, fps, duration, maximum video kbps (720, 540, 480), preview step
films = [
    ("hex", 30, 283, (2300, 1050, 620), 5),
    ("windborne", 30, 282.833333, (2650, 1200, 700), 5),
    ("highlight", 60, 26, (4300, 1700, 950), 1),
    ("full", 60, 155.65, (2900, 1400, 780), 3),
]


def encode(out, source, fps, seconds, peaks, step):
    out.mkdir()
    base = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-threads", "4",
            "-filter_threads", "2", "-i", source]
    args = []
    for i, (height, peak) in enumerate(zip((720, 540, 480), peaks)):
        v = f":v:{i}"
        args += ["-map", "0:v:0", "-map", "0:a:0",
                 "-filter"+v, f"fps={fps},scale=-2:{height}:flags=lanczos",
                 "-g"+v, str(fps*2), "-crf"+v, str((18, 21, 24)[i]),
                 "-maxrate"+v, f"{peak}k", "-bufsize"+v, f"{peak}k"]
    subprocess.run(base + args + [
        "-t", str(seconds), "-c:v", "libx264", "-preset", "veryfast", "-threads:v", "3",
        "-pix_fmt", "yuv420p", "-sc_threshold", "0", "-c:a", "aac", "-b:a", "96k",
        "-ar", "48000", "-ac", "2", "-f", "hls", "-hls_time", "2",
        "-hls_playlist_type", "vod", "-hls_flags", "independent_segments",
        "-var_stream_map", "v:0,a:0,name:720 v:1,a:1,name:540 v:2,a:2,name:480",
        "-master_pl_name", "index.m3u8", "-hls_segment_filename", str(out/"%v-%03d.ts"),
        str(out/"%v.m3u8")], check=True)
    master = out / "index.m3u8"
    master.write_bytes(master.read_bytes().rstrip() + b"\n")
    subprocess.run(base + ["-vf", f"fps=1/{step}:round=up,scale=160:90,tile=8x8",
                           "-frames:v", "1", "-q:v", "5", str(out/"preview.jpg")], check=True)


if __name__ == "__main__":
    root, *sources = sys.argv[1:]
    if len(sources) != len(films):
        sys.exit("Expected output folder followed by hex, windborne, highlight, full")
    Path(root).mkdir()
    for (name, *params), source in zip(films, sources):
        print(name, flush=True)
        encode(Path(root)/name, source, *params)
