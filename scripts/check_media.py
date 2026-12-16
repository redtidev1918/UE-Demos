"""Check the encoded HLS packets, including the first video packet in each segment."""
import json
import subprocess
from pathlib import Path
from encode_v3 import films


def probe(path, *args):
    return json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", *args, "-of", "json", str(path)]))


def eval_ratio(ratio):
    w, h = map(int, ratio.split(":"))
    return w / h


for name, fps, seconds, _, step in films:
    folder = Path("media/abr-v3") / name
    master = (folder / "index.m3u8").read_text()
    assert (folder / "preview.jpg").stat().st_size and seconds <= 64 * step
    for height in (480, 540, 720):
        assert f"{height}.m3u8" in master
        playlist = folder / f"{height}.m3u8"
        lines = playlist.read_text().splitlines()
        parts = [folder / s for s in lines if s.endswith(".ts")]
        lengths = [float(s[8:].rstrip(",")) for s in lines if s.startswith("#EXTINF:")]
        assert len(parts) == len(lengths) and all(t == 2 for t in lengths[:-1])
        assert abs(sum(lengths)-seconds) < .001, lengths[-1]
        streams = probe(parts[0], "-show_streams")["streams"]
        v, a = streams
        assert v["height"] == height and v["r_frame_rate"] == f"{fps}/1"
        assert v["codec_name"] == "h264" and a["codec_name"] == "aac" and a["channels"] == 2
        assert abs(eval_ratio(v["display_aspect_ratio"]) - 16/9) < .001
        # A new TS file starts at each keyframe. Check the full demuxed timeline.
        packets = probe(playlist, "-show_entries",
                        "packet=stream_index,pts_time,duration_time,flags")["packets"]
        video, audio = [[p for p in packets if p["stream_index"] == i] for i in range(2)]
        keys = [float(p["pts_time"]) for p in video if "K" in p["flags"]]
        assert len(keys) == len(parts) and all(abs(k-keys[0]-2*i)<.001 for i,k in enumerate(keys))
        assert len(video) == round(seconds*fps)
        offset = float(audio[0]["pts_time"]) - keys[0]
        drift = float(audio[-1]["pts_time"])+float(audio[-1]["duration_time"])-keys[0]-seconds
        print(name, height, len(keys), len(video), round(offset,4), round(drift,4),
              sum(p.stat().st_size for p in parts), flush=True)
        assert abs(offset) < .05 and abs(drift) < .1
