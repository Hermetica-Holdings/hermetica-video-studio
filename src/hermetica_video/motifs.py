"""Original cut-paper subjects for a composited illustration."""

import re

from PIL import ImageDraw

from .visuals import scene_art

COLORS = {
    "copper": "#b87352",
    "brick": "#a45948",
    "ink": "#293e48",
    "indigo": "#484c6d",
    "teal": "#53888a",
    "gold": "#cb9d63",
    "sage": "#91a38b",
    "sand": "#c5ac88",
    "rose": "#bf8d82",
    "ivory": "#e9dcc0",
}
MOTIFS = {
    "sailboat": r"\b(sailboats?|sails?|ships?|boats?)\b",
    "bridge": r"\b(bridges?|viaducts?)\b",
    "lighthouse": r"\b(lighthouses?|beacons?)\b",
    "tree": r"\b(trees?|forests?|woods?)\b",
    "birds": r"\b(birds?|gulls?|swallows?|flocks?)\b",
    "constellation": r"\b(constellations?|galaxies|starlight)\b",
    "vessel": r"\b(vases?|jars?|urns?|vessels?)\b",
    "cabin": r"\b(cabins?|cottages?|houses?)\b",
}


def named_subjects(text):
    return [
        name
        for name, expression in MOTIFS.items()
        if re.search(expression, text, re.IGNORECASE)
    ]


def stamp(image, name, x, scale, color):
    w, h = image.size
    anchor = {
        "sailboat": 0.79,
        "bridge": 0.77,
        "lighthouse": 0.78,
        "tree": 0.85,
        "cabin": 0.83,
        "vessel": 0.82,
        "birds": 0.42,
        "constellation": 0.32,
    }[name]
    unit = h * scale

    def coord(u, v):
        return (round(w * x + unit * u), round(h * anchor + unit * v))

    draw = ImageDraw.Draw(image, "RGBA")

    def poly(pts, fill):
        draw.polygon([coord(*p) for p in pts], fill=fill)

    def line(pts, fill, width=0.008):
        draw.line(
            [coord(*p) for p in pts],
            fill=fill,
            width=max(1, round(unit * width)),
            joint="curve",
        )

    def oval(a, b, fill):
        draw.ellipse([coord(*a), coord(*b)], fill=fill)

    dark = "#30414a"
    light = "#f3e1b9"
    gold = "#c3a573"
    if name == "sailboat":
        for y, span in [(0.033, 0.26), (0.058, 0.20), (0.09, 0.14), (0.12, 0.08)]:
            line(
                [(-span, y), (span * 0.35, y + 0.008), (span, y)],
                (235, 215, 170, 70),
                0.007,
            )
        poly(
            [
                (-0.38, -0.068),
                (0.40, -0.089),
                (0.28, -0.013),
                (0.10, 0.012),
                (-0.25, 0.008),
            ],
            dark,
        )
        poly([(-0.36, -0.065), (0.38, -0.086), (0.28, -0.045), (-0.29, -0.029)], color)
        line([(-0.03, -0.064), (-0.03, -0.69)], dark, 0.012)
        poly([(-0.046, -0.63), (-0.052, -0.135), (-0.30, -0.15)], light)
        poly([(-0.005, -0.55), (0.005, -0.133), (0.27, -0.155)], color)
        poly([(-0.046, -0.63), (-0.08, -0.17), (-0.123, -0.158)], (150, 112, 89, 100))
        for k in range(1, 5):
            yy = -0.60 + k * 0.095
            xx = -0.05 - (yy + 0.60) * 0.48
            line([(xx, yy), (-0.053, yy + 0.015)], (157, 128, 102, 110), 0.003)
        line(
            [(-0.34, -0.074), (-0.03, -0.68), (0.34, -0.079)], (61, 63, 60, 200), 0.004
        )
        poly([(-0.03, -0.69), (0.105, -0.68), (-0.03, -0.64)], "#aa5340")
    elif name == "bridge":
        line([(-0.72, -0.22), (0.72, -0.22)], dark, 0.045)
        line([(-0.73, -0.253), (0.73, -0.253)], light, 0.012)
        for cx in (-0.48, 0, 0.48):
            line(
                [
                    (cx - 0.22, -0.008),
                    (cx - 0.19, -0.11),
                    (cx - 0.115, -0.17),
                    (cx, -0.192),
                    (cx + 0.11, -0.17),
                    (cx + 0.19, -0.11),
                    (cx + 0.22, -0.008),
                ],
                color,
                0.044,
            )
        for u in (-0.72, -0.24, 0.24, 0.72):
            poly(
                [
                    (u - 0.024, -0.22),
                    (u + 0.024, -0.22),
                    (u + 0.042, 0.04),
                    (u - 0.038, 0.04),
                ],
                dark,
            )
    elif name == "lighthouse":
        poly([(-0.18, 0), (-0.09, -0.52), (0.08, -0.52), (0.145, 0)], light)
        poly([(-0.12, -0.30), (0.104, -0.30), (0.12, -0.215), (-0.131, -0.215)], color)
        poly([(-0.105, -0.52), (-0.095, -0.62), (0.09, -0.62), (0.103, -0.52)], dark)
        poly([(-0.071, -0.535), (-0.065, -0.60), (0.057, -0.60), (0.065, -0.535)], gold)
        poly([(-0.135, -0.62), (0, -0.72), (0.135, -0.62)], color)
    elif name == "tree":
        line([(0, 0.01), (-0.01, -0.51)], dark, 0.052)
        for u, v, r in [
            (-0.14, -0.33, 0.13),
            (0.13, -0.41, 0.15),
            (-0.1, -0.52, 0.14),
            (0, -0.63, 0.13),
            (0, -0.43, 0.19),
        ]:
            oval((u - r, v - r), (u + r, v + r), color)
        for u, v in [(-0.14, -0.4), (0.15, -0.45), (-0.09, -0.55)]:
            line([(0, -0.18), (-0.01, -0.32), (u, v)], dark, 0.012)
    elif name == "birds":
        for dx, dy, k in [
            (-0.20, 0, 1),
            (0.05, -0.10, 0.7),
            (0.22, 0.025, 0.5),
            (-0.02, 0.11, 0.6),
        ]:
            line(
                [
                    (dx - 0.092 * k, dy - 0.035 * k),
                    (dx - 0.037 * k, dy - 0.024 * k),
                    (dx, dy),
                    (dx + 0.044 * k, dy - 0.041 * k),
                    (dx + 0.1 * k, dy - 0.057 * k),
                ],
                dark,
                0.009,
            )
    elif name == "constellation":
        pts = [
            (-0.31, 0.06),
            (-0.1, -0.09),
            (0.04, -0.045),
            (0.13, -0.19),
            (0.32, -0.14),
        ]
        line(pts, (230, 218, 178, 140), 0.003)
        for u, v in pts:
            oval((u - 0.012, v - 0.012), (u + 0.012, v + 0.012), light)
    elif name == "cabin":
        poly([(-0.23, 0), (-0.23, -0.25), (0.21, -0.25), (0.21, 0)], color)
        poly([(-0.28, -0.25), (-0.035, -0.45), (0.27, -0.25)], dark)
        poly([(-0.13, -0.04), (-0.13, -0.17), (-0.04, -0.17), (-0.04, -0.04)], gold)
        poly([(0.06, 0), (0.06, -0.17), (0.14, -0.17), (0.14, 0)], dark)
    else:
        shape = [
            (-0.13, -0.55),
            (-0.105, -0.44),
            (-0.22, -0.28),
            (-0.19, -0.11),
            (-0.09, 0),
            (0.09, 0),
            (0.19, -0.11),
            (0.22, -0.28),
            (0.105, -0.44),
            (0.13, -0.55),
        ]
        poly(shape, color)
        oval((-0.13, -0.58), (0.13, -0.52), dark)
        for off in (0, 0.025, 0.05):
            line(
                [
                    (-0.195, -0.30 + off),
                    (-0.08, -0.27 + off),
                    (0.08, -0.27 + off),
                    (0.195, -0.30 + off),
                ],
                light,
                0.009,
            )


def compose(text, size, direction="", layers=()):
    image = scene_art(text, size, direction)
    ordered = []
    seen = set()
    for layer in layers:
        if layer["subject"] not in seen:
            ordered.append(layer)
            seen.add(layer["subject"])
    for name in named_subjects(direction + " " + text):
        if name not in seen:
            ordered.append(
                {
                    "subject": name,
                    "placement": "center",
                    "depth": "near",
                    "color": "copper",
                }
            )
            seen.add(name)
    for i, item in enumerate(ordered[:3]):
        x = {"left": 0.30, "center": 0.50, "right": 0.71}[item["placement"]]
        if i and item["placement"] == "center":
            x = 0.73 if i == 1 else 0.27
        stamp(
            image,
            item["subject"],
            x,
            {"near": 0.65, "middle": 0.47, "far": 0.32}[item["depth"]],
            COLORS[item["color"]],
        )
    return image
