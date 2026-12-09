"""Paint original motion-graphics plates and prepare photographs for camera movement."""

import hashlib
import math
import random
import re

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps
from pillow_heif import register_heif_opener

from .project import ASSETS

register_heif_opener()

THEMES = {
    "river": {
        "river",
        "water",
        "moon",
        "rain",
        "ocean",
        "sea",
        "waves",
        "stair",
        "bridge",
        "flood",
        "boat",
    },
    "clay": {
        "god",
        "gods",
        "clay",
        "figure",
        "potter",
        "ear",
        "statue",
        "workshop",
        "pot",
        "repair",
    },
    "town": {
        "town",
        "door",
        "house",
        "neighbour",
        "city",
        "street",
        "baker",
        "window",
        "council",
        "village",
    },
    "sky": {
        "stars",
        "space",
        "sky",
        "planet",
        "galaxy",
        "cosmos",
        "night",
        "sunset",
        "desert",
        "mountain",
        "sun",
    },
    "paper": {
        "chalk",
        "card",
        "line",
        "record",
        "writing",
        "pencil",
        "paper",
        "draw",
        "story",
        "book",
        "fish",
    },
}
PALETTES = {
    "river": ((17, 42, 65), (192, 145, 121), (28, 65, 74)),
    "clay": ((43, 31, 37), (210, 149, 108), (96, 61, 51)),
    "town": ((39, 45, 63), (215, 162, 120), (85, 74, 67)),
    "sky": ((18, 29, 55), (177, 121, 111), (56, 62, 80)),
    "paper": ((98, 76, 67), (228, 194, 140), (109, 87, 73)),
    "abstract": ((34, 53, 64), (199, 143, 112), (56, 96, 96)),
}


def theme_for(text):
    words = set(re.findall(r"[a-z]+", text.lower()))
    hits = {name: len(words & tags) for name, tags in THEMES.items()}
    return max(hits, key=hits.get) if any(hits.values()) else "abstract"


def font(name, size):
    return ImageFont.truetype(str(ASSETS / "fonts" / name), max(9, round(size)))


def scene_art(text, size, direction=""):
    w, h = size
    seed = int.from_bytes(
        hashlib.sha256((direction + "\n" + text).encode()).digest()[:8], "big"
    )
    rng = random.Random(seed)
    theme = (
        theme_for(direction)
        if direction and theme_for(direction) != "abstract"
        else theme_for(text)
    )
    top, bottom, land = PALETTES[theme]
    if re.search(r"\b(blue|cool|midnight|indigo)\b", direction, re.IGNORECASE):
        top, bottom = (15, 32, 68), (132, 177, 181)
    elif re.search(r"\b(red|warm|amber|copper)\b", direction, re.IGNORECASE):
        top, bottom = (68, 34, 44), (218, 145, 94)
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    floor = np.asarray(top) + (np.asarray(bottom) - top) * np.power(y, 0.85)
    grain = np.random.default_rng(seed).normal(0, 1.5, (h, w, 1)).astype(np.float32)
    arr = np.clip(floor + grain, 0, 255).astype(np.uint8)
    im = Image.fromarray(arr)
    draw = ImageDraw.Draw(im, "RGBA")

    def points(seq):
        return [(round(x * w), round(y * h)) for x, y in seq]

    def poly(coords, fill):
        draw.polygon(points(coords), fill=fill)

    def line(coords, fill, width=1):
        draw.line(points(coords), fill=fill, width=max(1, round(width * w / 1280)))

    def ellipse(x, y, rx, ry, fill, outline=None, width=1):
        draw.ellipse(
            (
                round((x - rx) * w),
                round((y - ry) * h),
                round((x + rx) * w),
                round((y + ry) * h),
            ),
            fill=fill,
            outline=outline,
            width=max(1, round(width * w / 1280)),
        )

    horizon = rng.uniform(0.52, 0.67)
    if theme in {"river", "sky", "town"}:
        sx = rng.uniform(0.27, 0.75)
        sy = rng.uniform(0.18, 0.4)
        radius = rng.uniform(0.032, 0.059)
        for mul in (2.15, 1.7, 1.35):
            ellipse(sx, sy, radius * mul, radius * w / h * mul, (255, 215, 157, 8))
        ellipse(sx, sy, radius, radius * w / h, (250, 215, 160, 230))
        for _ in range(160 if theme == "sky" else 32):
            x, ypos = rng.random(), rng.random() * horizon
            if abs(x - sx) + abs(ypos - sy) < radius * 2:
                continue
            rad = rng.uniform(0.0003, 0.0011)
            ellipse(x, ypos, rad, rad * w / h, (255, 241, 217, rng.randint(40, 190)))
        for layer in range(4):
            base = horizon + 0.039 * layer
            coords = [
                (
                    j / 45,
                    base + 0.043 * math.sin(j / 6 + layer) + rng.uniform(-0.012, 0.012),
                )
                for j in range(46)
            ]
            fill = tuple(round(c * (1.2 - layer * 0.12)) for c in land)
            poly([*coords, (1, 1), (0, 1)], (*fill, 235))
        if theme == "river":
            head = horizon + 0.1
            poly(
                [
                    (0, head + 0.12),
                    (0.55, head),
                    (0.88, head + 0.024),
                    (1, head + 0.12),
                    (1, 1),
                    (0, 1),
                ],
                (50, 82, 88, 255),
            )
            for _ in range(580):
                yy = rng.uniform(head + 0.03, 1.01)
                spread = (yy - head) * 0.49
                xx = rng.gauss(sx, spread + 0.015)
                ln = rng.uniform(0.003, 0.051) * (yy + 0.1)
                if 0.04 < xx < 0.98:
                    line(
                        [(xx, yy), (xx + ln, yy - rng.uniform(0, 0.002))],
                        (244, 209, 161, rng.randint(16, 120)),
                    )
            for bank in (0, 1):
                for _ in range(65):
                    x = bank + rng.uniform(-0.13, 0.13)
                    line(
                        [
                            (x, 1.05),
                            (x + rng.uniform(-0.03, 0.03), rng.uniform(0.79, 1)),
                        ],
                        (23, 49, 51, 165),
                        1.4,
                    )
        if theme == "town":
            for _ in range(55):
                x = rng.uniform(-0.05, 1)
                ww = rng.uniform(0.018, 0.085)
                yy = rng.uniform(0.6, 0.95)
                hh = rng.uniform(0.035, 0.16)
                poly(
                    [
                        (x, yy),
                        (x, yy - hh),
                        (x + ww * 0.47, yy - hh - 0.027),
                        (x + ww, yy - hh),
                        (x + ww, yy),
                    ],
                    (39, 51, 58, 235),
                )
                if rng.random() < 0.7:
                    poly(
                        [
                            (x + ww * 0.4, yy - 0.02),
                            (x + ww * 0.4, yy - 0.041),
                            (x + ww * 0.55, yy - 0.041),
                            (x + ww * 0.55, yy - 0.02),
                        ],
                        (233, 173, 107, 210),
                    )
    elif theme == "clay":
        cx = rng.uniform(0.44, 0.62)
        poly([(0, 0.77), (1, 0.67), (1, 1), (0, 1)], (51, 39, 39, 220))
        ellipse(cx, 0.84, 0.185, 0.038, (38, 26, 26, 135))
        profiles = [
            (0.28, 0.039),
            (0.32, 0.049),
            (0.38, 0.044),
            (0.42, 0.087),
            (0.51, 0.104),
            (0.59, 0.068),
            (0.71, 0.111),
            (0.82, 0.132),
        ]
        poly(
            [(cx - r, yy) for yy, r in profiles]
            + [(cx + r, yy) for yy, r in profiles[::-1]],
            (198, 138, 94, 255),
        )
        ellipse(cx, 0.255, 0.047, 0.074, (207, 148, 103, 255))
        for i in range(38):
            xx = cx + 0.0031 * i - 0.052
            line(
                [(xx, 0.49), (xx + 0.008, 0.59), (xx + 0.035, 0.79)],
                (100, 68, 53, 45),
                1.3,
            )
        for sign in (-1, 1):
            line(
                [
                    (cx + sign * 0.083, 0.425),
                    (cx + sign * 0.11, 0.53),
                    (cx + sign * 0.025, 0.56),
                ],
                (113, 73, 56, 180),
                3,
            )
        line([(cx - 0.025, 0.255), (cx - 0.009, 0.251)], (71, 54, 47, 160), 2)
        line([(cx + 0.009, 0.251), (cx + 0.026, 0.255)], (71, 54, 47, 160), 2)
    elif theme == "paper":
        for offset in range(3):
            poly(
                [
                    (0.22 + offset * 0.026, 0.18 + offset * 0.023),
                    (0.78 + offset * 0.02, 0.23 + offset * 0.014),
                    (0.73 + offset * 0.02, 0.84 + offset * 0.018),
                    (0.18 + offset * 0.02, 0.76 + offset * 0.02),
                ],
                (188 + offset * 13, 159 + offset * 13, 114 + offset * 12, 255),
            )
        for j in range(9):
            xx = 0.34
            yy = 0.32 + j * 0.046
            while xx < 0.66:
                length = rng.uniform(0.015, 0.073)
                coords = [
                    (
                        xx + k * length / 7,
                        yy
                        + 0.005 * math.sin(k * 2 + rng.random())
                        + (xx - 0.34) * 0.07,
                    )
                    for k in range(8)
                ]
                line(coords, (72, 65, 52, rng.randint(90, 180)), 1.8)
                xx += length + rng.uniform(0.012, 0.022)
    else:
        for j in range(110):
            phase = j * 0.023 + rng.uniform(-0.01, 0.01)
            coords = [
                (
                    i / 110,
                    0.49
                    + 0.18 * math.sin(i / 23 + phase)
                    + 0.13 * math.cos(i / 13 - phase)
                    + j * 0.0026
                    - 0.15,
                )
                for i in range(111)
            ]
            line(coords, (248, 211, 163, 75), 1)
    return im


def prepare_photo(source, size):
    w, h = size
    with Image.open(source) as raw:
        raw.load()
        picture = ImageOps.exif_transpose(raw).convert("RGB")
    ratio = picture.width / picture.height
    if ratio > 1.25 and ratio < 2.6:
        return ImageOps.fit(
            picture, size, method=Image.Resampling.LANCZOS, centering=(0.5, 0.48)
        )
    base = ImageOps.fit(
        picture, (max(w // 5, 1), max(h // 5, 1)), method=Image.Resampling.LANCZOS
    )
    base = (
        ImageEnhance.Brightness(base.filter(ImageFilter.GaussianBlur(18)))
        .enhance(0.49)
        .resize(size, Image.Resampling.BICUBIC)
    )
    thumb = ImageOps.contain(
        picture, (round(w * 0.88), round(h * 0.94)), Image.Resampling.LANCZOS
    )
    base.paste(thumb, ((w - thumb.width) // 2, (h - thumb.height) // 2))
    return base


def wrap_title(text, face, width):
    draw = ImageDraw.Draw(Image.new("L", (1, 1)))
    rows = []
    for word in text.split():
        if not rows or draw.textlength(rows[-1] + " " + word, font=face) > width:
            rows.append(word)
        else:
            rows[-1] += " " + word
    return rows


def title_card(title, size):
    w, h = size
    image = Image.new("RGBA", size, (0, 0, 0, 0))
    mask = np.linspace(0.78, 0, w, dtype=np.float32) ** 1.4
    mask = np.broadcast_to((mask * 245).astype("uint8"), (h, w))
    wash = Image.new("RGBA", size, (12, 19, 23))
    wash.putalpha(Image.fromarray(mask))
    image.alpha_composite(wash)
    draw = ImageDraw.Draw(image)
    margin = round(w * 0.072)
    size_px = h * 0.119
    while True:
        face = font("Instrument-Serif.ttf", size_px)
        rows = wrap_title(title, face, w * 0.68)
        if len(rows) * size_px * 1.11 < h * 0.59 or size_px <= h * 0.034:
            break
        size_px *= 0.9
    yy = h * 0.53 - len(rows) * size_px * 0.55
    for row in rows:
        draw.text((margin, round(yy)), row, font=face, fill="#fff5df", stroke_width=0)
        yy += size_px * 1.08
    return image
