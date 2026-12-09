"""Independently decode a completed YouTube package with PyAV."""

import hashlib
import json
import re
import struct
import sys
from pathlib import Path

import av
import numpy as np


def milliseconds(srt_time):
    hour, minute, second, millisecond = map(int, re.split("[:,]", srt_time))
    return ((hour * 60 + minute) * 60 + second) * 1000 + millisecond


def check(folder):
    folder = Path(folder)
    p = json.loads((folder / "production.json").read_text())
    movie = folder / "film.mp4"
    with movie.open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == p["sha256"]
    with movie.open("rb") as f:
        atoms = []
        while len(head := f.read(8)) == 8:
            size, typ = struct.unpack(">I4s", head)
            if size == 1:
                size = struct.unpack(">Q", f.read(8))[0]
                header = 16
            else:
                header = 8
            atoms.append(typ)
            assert size >= header
            if typ == b"mdat":
                break
            f.seek(size - header, 1)
    assert b"moov" in atoms and atoms.index(b"moov") < atoms.index(b"mdat")
    with av.open(str(movie)) as c:
        v, a, s = c.streams.video[0], c.streams.audio[0], c.streams.subtitles[0]
        assert (
            v.codec_context.name == "h264" and v.codec_context.format.name == "yuv420p"
        )
        assert (v.width, v.height) == (p["width"], p["height"]) and round(
            float(v.average_rate), 2
        ) == p["fps"]
        assert (
            a.codec_context.name == "aac"
            and a.codec_context.sample_rate == 48000
            and a.codec_context.layout.name == "stereo"
        )
        assert s.codec_context.name == "mov_text"
        n = 0
        last = -1
        for frame in c.decode(v):
            assert frame.pts > last
            assert frame.format.name == "yuv420p"
            # H.273 value 1 denotes BT.709 for each colour field and limited range.
            assert (
                frame.color_range,
                frame.colorspace,
                frame.color_primaries,
                frame.color_trc,
            ) == (1, 1, 1, 1)
            assert abs(float(frame.pts * v.time_base) - n / p["fps"]) < 0.001
            last = frame.pts
            n += 1
        assert (
            n == p["shots"][-1]["to_frame"] == round(p["duration_seconds"] * p["fps"])
        )
        assert (
            abs(float(last * v.time_base) + 1 / p["fps"] - p["duration_seconds"])
            < 0.055
        )
    with av.open(str(movie)) as c:
        a = c.streams.audio[0]
        count = 0
        energy = 0.0
        peak = 0.0
        audio_end = 0.0
        for fr in c.decode(a):
            values = fr.to_ndarray()
            peak = max(peak, float(np.max(np.abs(values))))
            energy += float(np.sum(values.astype("float64") ** 2))
            count += values.size
            audio_end = float(fr.pts * fr.time_base) + fr.samples / fr.sample_rate
        assert 0.001 < np.sqrt(energy / count) < 0.6 and peak < 1.01
        assert abs(audio_end - p["duration_seconds"]) < 0.08
    transcript = (folder / "transcript.txt").read_text().split()
    spoken = " ".join(t["text"] for t in p["timings"]).split()
    assert [x for x in spoken if any(c.isalnum() for c in x)] == [
        x for x in transcript if any(c.isalnum() for c in x)
    ]
    subtitle = (folder / "captions.srt").read_text()
    blocks = re.split(r"\n\s*\n", subtitle.strip())
    assert (
        " ".join(" ".join(chunk.splitlines()[2:]) for chunk in blocks).split() == spoken
    )
    declared = []
    for i, block in enumerate(blocks, 1):
        ordinal, time_span, *lines = block.splitlines()
        start, end = map(milliseconds, time_span.split(" --> "))
        assert (
            int(ordinal) == i and 0 <= start < end <= p["duration_seconds"] * 1000 + 1
        )
        if declared:
            assert start >= declared[-1][1]
        declared.append((start, end, "\n".join(lines)))
    embedded = []
    with av.open(str(movie)) as container:
        for packet in container.demux(container.streams.subtitles[0]):
            raw = bytes(packet)
            length = int.from_bytes(raw[:2], "big")
            if length:
                start = round(packet.pts * packet.time_base * 1000)
                end = round((packet.pts + packet.duration) * packet.time_base * 1000)
                embedded.append((start, end, raw[2 : 2 + length].decode("utf-8")))
    assert embedded == declared
    return {
        "duration_seconds": p["duration_seconds"],
        "video_frames": n,
        "resolution": [p["width"], p["height"]],
        "audio_end_seconds": round(audio_end, 3),
        "audio_peak": round(peak, 3),
        "audio_channels": 2,
        "audio_hz": 48000,
        "subtitle_cues": len(blocks),
        "words": len(transcript),
        "sha256": p["sha256"],
    }


if __name__ == "__main__":
    print(json.dumps(check(sys.argv[1]), indent=2))
