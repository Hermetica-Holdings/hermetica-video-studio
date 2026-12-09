"""Decode the four-second Head of a God example and measure localised subject motion."""

import json
import sys

import av
import numpy as np


def inspect(path):
    frames = {}
    with av.open(str(path)) as movie:
        video = movie.streams.video[0]
        assert video.codec_context.name == "h264" and video.average_rate == 24
        assert (video.width, video.height) == (1280, 720) and not movie.streams.audio
        n = 0
        for n, frame in enumerate(movie.decode(video=0), start=1):
            assert abs(float(frame.pts * frame.time_base) - (n - 1) / 24) < 0.001
            if n - 1 in (0, 24, 36, 72, 95):
                frames[n - 1] = frame.to_ndarray(format="rgb24").astype(np.int16)
    assert n == 96
    face, pedestal = [], []
    for index in (24, 36, 72):
        delta = np.abs(frames[index] - frames[0])
        face.append(float(delta[130:440, 500:800].mean()))
        pedestal.append(float(delta[640:696, 450:820].mean()))
    assert min(face) > 5 and max(pedestal) < 2, (face, pedestal)
    loop_delta = np.abs(frames[95] - frames[0])[130:440, 500:800].mean()
    assert loop_delta < max(face) * 0.55
    return {
        "frames": n,
        "fps": 24,
        "resolution": [1280, 720],
        "face_mean_change": [round(v, 2) for v in face],
        "stationary_pedestal_mean_change": [round(v, 2) for v in pedestal],
    }


if __name__ == "__main__":
    print(json.dumps(inspect(sys.argv[1]), indent=2))
