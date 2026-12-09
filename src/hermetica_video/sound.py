"""An original, deterministic stereo score synthesized without sample libraries."""

import math
import wave

import numpy as np


def score(path, seconds, seed):
    rate = 48000
    total = math.ceil(seconds * rate)
    changes = [(0, 7, 14), (-5, 2, 9), (-2, 5, 12), (-7, 0, 7)]
    base = (130.8128, 146.8324, 164.8138)[seed % 3]
    with wave.open(str(path), "wb") as dest:
        dest.setparams((2, 2, rate, 0, "NONE", "not compressed"))
        for at in range(0, total, rate):
            t = np.arange(at, min(total, at + rate), dtype=np.float64) / rate
            step = np.floor(t / 8).astype(np.int64)
            phase = t % 8
            pad = np.zeros((t.size, 2))
            for move in np.unique(step):
                take = step == move
                notes = changes[int(move) % len(changes)]
                window = (1 - np.exp(-phase[take] * 1.8)) * np.clip(
                    (8 - phase[take]) / 1.1, 0, 1
                )
                for j, note in enumerate(notes):
                    hz = base * 2 ** (note / 12)
                    for channel, detune in enumerate((0.9994, 1.0006)):
                        angle = 2 * np.pi * hz * detune * t[take]
                        pad[take, channel] += (
                            (np.sin(angle) + 0.13 * np.sin(angle * 2.002))
                            * window
                            * (0.020 - j * 0.003)
                        )
            beat = t % 2
            note = np.array([0, 7, 12, 14, 12, 7, 5, 2])[
                (np.floor(t / 2).astype(int) + seed) % 8
            ]
            tone = base * 2 * 2 ** (note / 12)
            attack = 1 - np.exp(-beat * 23)
            pluck = (
                0.017 * attack * np.exp(-beat * 2.3) * np.sin(2 * np.pi * tone * beat)
            )
            pad += pluck[:, None] * np.array([0.85, 1.0])
            fade = np.minimum(np.clip(t / 2.4, 0, 1), np.clip((seconds - t) / 3, 0, 1))
            dest.writeframesraw(
                (np.clip(pad * fade[:, None], -1, 1) * 32767).astype("<i2").tobytes()
            )
