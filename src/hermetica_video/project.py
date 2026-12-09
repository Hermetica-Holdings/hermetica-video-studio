"""Shared film settings, script segmentation and editable media catalogue."""

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from pillow_heif import register_heif_opener

register_heif_opener()

ASSETS = Path(__file__).parent / "assets"
SIZES = {
    "preview": (854, 480),
    "720p": (1280, 720),
    "1080p": (1920, 1080),
    "2160p": (3840, 2160),
}
VOICES = {
    "af_heart": "Heart · US English",
    "am_michael": "Michael · US English",
    "bf_emma": "Emma · UK English",
    "bm_george": "George · UK English",
}
STYLES = {
    "cinematic": "Archive cinema",
    "photos": "Photo essay",
    "illustrated": "Generated illustrations",
}
PHOTO_TYPES = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".heic", ".heif"}
VIDEO_TYPES = {".mp4", ".mov", ".m4v", ".webm"}
FPS = 24
PHOTO_MOTION = {
    "camera": "Camera zoom",
    "portrait": "Portrait · turn and blink",
    "water": "Water · rippling surface",
    "brush": "Motion brush · move an area",
}


@dataclass(frozen=True)
class Project:
    title: str
    script: str
    style: str = "cinematic"
    voice: str = "bf_emma"
    speed: float = 1.0
    quality: str = "1080p"
    music: bool = True
    captions: bool = False
    prompt: str = ""
    illustrator_model: str = ""
    photo_motion: str = "camera"

    def validate(self):
        if self.photo_motion not in PHOTO_MOTION:
            raise ValueError("Choose a listed photo motion.")
        if not self.title.strip() or len(self.title) > 180:
            raise ValueError("Give the film a title of 1 to 180 characters.")
        if not self.script.strip() or not any(ch.isalnum() for ch in self.script):
            raise ValueError("Paste the script you want the narrator to read.")
        if (
            self.quality not in SIZES
            or self.style not in STYLES
            or self.voice not in VOICES
        ):
            raise ValueError("Choose a listed resolution, visual style and narrator.")
        if not 0.75 <= self.speed <= 1.35:
            raise ValueError("Choose a narration speed between 0.75 and 1.35.")
        if len(self.prompt) > 2000:
            raise ValueError("Keep the visual direction under 2,000 characters.")
        if self.illustrator_model and (
            self.style != "illustrated"
            or not re.fullmatch(r"[\w./:-]{1,100}", self.illustrator_model)
        ):
            raise ValueError(
                "Choose Generated illustrations and enter a local Ollama model name."
            )


@dataclass(frozen=True)
class Line:
    text: str
    paragraph: int


def lines(script: str) -> list[Line]:
    result = []
    for paragraph, block in enumerate(re.split(r"\n\s*\n", script.strip())):
        # Bound each TTS request. Keep the original text and every word in order.
        for sentence in re.split(
            r"(?<=[.!?…])\s+|(?<=[\"”’])\s+(?=[A-Z])", " ".join(block.split())
        ):
            if not any(ch.isalnum() for ch in sentence):
                continue
            words = sentence.split()
            group = []
            length = 0
            for word in words:
                if len(word) > 350:
                    raise ValueError(
                        "Separate very long unbroken text into pronounceable words."
                    )
                if group and (length + len(word) > 280 or len(group) >= 38):
                    result.append(Line(" ".join(group), paragraph))
                    group, length = [], 0
                group.append(word)
                length += len(word) + 1
            if group:
                result.append(Line(" ".join(group), paragraph))
    return result


def catalogue():
    return json.loads((ASSETS / "catalog.json").read_text(encoding="utf-8"))


def demo_script():
    return (ASSETS / "every-god-needs-a-human.txt").read_text(encoding="utf-8").strip()


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def timecode(seconds, separator=","):
    ms = round(seconds * 1000)
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, ms = divmod(rem, 1000)
    return f"{h:02}:{m:02}:{s:02}{separator}{ms:03}"


def subtitle_cues(timings):
    cues = []
    for part in timings:
        words = part["text"].split()
        groups, group = [], []
        for word in words:
            if group and len(" ".join([*group, word])) > 66:
                groups.append(" ".join(group))
                group = []
            group.append(word)
        if group:
            groups.append(" ".join(group))
        length = sum(len(g) for g in groups)
        start = part["start"]
        used = 0
        for group in groups:
            used += len(group)
            end = part["start"] + (part["end"] - part["start"]) * used / length
            cues.append((start, end, group))
            start = end
    return cues


def subtitles(timings):
    return "\n".join(
        f"{i}\n{timecode(a)} --> {timecode(b)}\n{text}\n"
        for i, (a, b, text) in enumerate(subtitle_cues(timings), 1)
    )
