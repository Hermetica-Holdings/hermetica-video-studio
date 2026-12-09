"""Verify the local voice files and synthesize the entire script on CPU."""

import hashlib
import os
import wave
from functools import lru_cache
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen

import numpy as np

from .project import digest, lines

RELEASE = (
    "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
)
FILES = {
    "kokoro-v1.0.int8.onnx": (
        92361271,
        "6e742170d309016e5891a994e1ce1559c702a2ccd0075e67ef7157974f6406cb",
    ),
    "voices-v1.0.bin": (
        28214398,
        "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
    ),
}
RATE = 24000


def cache_dir():
    return Path(
        os.environ.get(
            "HERMETICA_VIDEO_MODELS", Path.home() / ".cache/hermetica-video/models"
        )
    )


def ensure_models(folder=None, progress=lambda *args: None):
    folder = Path(folder or cache_dir())
    folder.mkdir(parents=True, exist_ok=True)
    for name, (size, checksum) in FILES.items():
        target = folder / name
        if (
            target.is_file()
            and target.stat().st_size == size
            and digest(target) == checksum
        ):
            continue
        progress(f"Downloading and verifying the local voice file {name}", 0.02)
        temp = None
        try:
            with NamedTemporaryFile(dir=folder, delete=False) as out:
                temp = Path(out.name)
                with urlopen(
                    Request(
                        RELEASE + name,
                        headers={"User-Agent": "Hermetica-Video-Studio/0.1"},
                    ),
                    timeout=90,
                ) as response:
                    hasher, count = hashlib.sha256(), 0
                    while block := response.read(1024 * 1024):
                        count += len(block)
                        if count > size:
                            raise ValueError("Unexpected size for the voice model.")
                        out.write(block)
                        hasher.update(block)
            if count != size or hasher.hexdigest() != checksum:
                raise ValueError(
                    "The voice model checksum did not match. Retry the download."
                )
            os.replace(temp, target)
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)
    return folder


@lru_cache(maxsize=1)
def engine(folder):
    import onnxruntime as ort
    from kokoro_onnx import Kokoro

    options = ort.SessionOptions()
    options.intra_op_num_threads = min(os.cpu_count() or 2, 4)
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(
        str(folder / "kokoro-v1.0.int8.onnx"),
        sess_options=options,
        providers=["CPUExecutionProvider"],
    )
    return Kokoro.from_session(session, str(folder / "voices-v1.0.bin"))


def narrate(project, path, progress, synthesizer=None):
    pieces = lines(project.script)
    if synthesizer is None:
        synthesizer = engine(ensure_models(progress=progress)).create
    lang = "en-gb" if project.voice.startswith("b") else "en-us"
    timings, position = [], 0
    with wave.open(str(path), "wb") as dest:
        dest.setparams((1, 2, RATE, 0, "NONE", "not compressed"))

        def pause(seconds):
            nonlocal position
            length = round(seconds * RATE)
            dest.writeframesraw(b"\x00\x00" * length)
            position += length

        pause(0.8)
        for i, line in enumerate(pieces):
            progress(
                f"Narrating passage {i + 1} of {len(pieces)}",
                0.04 + 0.38 * i / len(pieces),
            )
            if not any(c.isalnum() for c in line.text):
                raise ValueError(
                    "A passage contains only symbols. Give it spoken words or attach it to a sentence."
                )
            samples, rate = synthesizer(
                line.text, voice=project.voice, speed=project.speed, lang=lang
            )
            samples = np.asarray(samples, dtype=np.float32).reshape(-1)
            if rate != RATE or not samples.size or not np.isfinite(samples).all():
                raise ValueError(f"The narrator could not read passage {i + 1}.")
            start = position / RATE
            dest.writeframesraw(
                (np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes()
            )
            position += samples.size
            timings.append(
                {
                    "text": line.text,
                    "paragraph": line.paragraph,
                    "start": start,
                    "end": position / RATE,
                }
            )
            border = i + 1 < len(pieces) and line.paragraph != pieces[i + 1].paragraph
            pause(0.39 if border else 0.13)
        pause(0.8)
    return timings, position / RATE
