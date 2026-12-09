"""Animate a single face with local LivePortrait inference and the MIT YuNet detector."""

import math
import os

import numpy as np
import onnxruntime as ort
from PIL import Image

from .weights import cache_dir, verified_file

LIVE_URL = "https://huggingface.co/warmshao/FasterLivePortrait/resolve/eb937f4bec7186598df2d1f68e1ddbb488ae1de5/liveportrait_onnx/"
YUNET_URL = "https://huggingface.co/opencv/face_detection_yunet/resolve/3cc26e7f1014a5ee5d74a42acee58bafc9d0a310/"
DETECTOR = "face_detection_yunet_2023mar"
MODELS = {
    DETECTOR: (
        232589,
        "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
    ),
    "appearance_feature_extractor": (
        3355896,
        "d070afccca7f528ffb0ef5052b21588b42225a996661833f7bdede562d1ab921",
    ),
    "motion_extractor": (
        112648514,
        "219a46174297b2b411bb3c5dce48d3a8c8e07a9d82120a0da21f49f58b67fca6",
    ),
    "stitching": (
        182363,
        "8e33658425e3f1014dc35b28f60ca7459189e8f78f20540262a2fe5ac1dc6ec7",
    ),
    "stitching_eye": (
        580926,
        "b9a2086c4d757c9be71b9b290d020678406da6a33c6247252c4bb0aeeff48afc",
    ),
    "warping_spade": (
        421233096,
        "b0e7a566db8fba690c23523bcd2faa4f0d13f05418db84a779397a851062ad69",
    ),
}


def ensure_portrait_models(announce):
    folder = cache_dir() / "portrait"
    for stem, (size, sha) in MODELS.items():
        name = stem + ".onnx"
        url = YUNET_URL if stem == DETECTOR else LIVE_URL
        verified_file(folder, name, size, sha, url + name, announce)
    return folder


def session(folder, stem):
    options = ort.SessionOptions()
    options.intra_op_num_threads = min(os.cpu_count() or 2, 4)
    options.inter_op_num_threads = 1
    options.enable_cpu_mem_arena = False
    return ort.InferenceSession(
        str(folder / (stem + ".onnx")), options, providers=["CPUExecutionProvider"]
    )


def face_box(image, detector):
    """Select the largest confident face in a letterboxed 640px detector input."""
    scale = 640 / max(image.size)
    small = image.resize(
        (max(1, round(image.width * scale)), max(1, round(image.height * scale))),
        Image.Resampling.BILINEAR,
    )
    field = np.zeros((640, 640, 3), dtype=np.float32)
    field[: small.height, : small.width] = np.asarray(small)[:, :, ::-1]
    raw = detector.run(None, {"input": field.transpose(2, 0, 1)[None]})
    outputs = {o.name: v[0] for o, v in zip(detector.get_outputs(), raw, strict=True)}
    candidates = []
    for stride in (8, 16, 32):
        scores = np.sqrt(
            np.clip(outputs[f"cls_{stride}"] * outputs[f"obj_{stride}"], 0, 1)
        ).ravel()
        for i in np.flatnonzero(scores >= 0.65):
            row, col = divmod(int(i), 640 // stride)
            dx, dy, lw, lh = outputs[f"bbox_{stride}"][i]
            cx, cy = (col + dx) * stride / scale, (row + dy) * stride / scale
            width, height = np.exp([lw, lh]) * stride / scale
            if 0 <= cx < image.width and 0 <= cy < image.height:
                candidates.append(
                    (float(width * height * scores[i] ** 2), cx, cy, width, height)
                )
    if not candidates:
        raise ValueError(
            "No clear face was found. Use a closer, front-facing portrait or choose Centre crop in Animate a photo."
        )
    _, cx, cy, width, height = max(candidates, key=lambda item: item[0])
    return square_box(
        image.size, cx, cy - height * 0.04, max(width * 1.95, height * 1.75)
    )


def square_box(size, cx, cy, side):
    width, height = size
    side = min(width, height, max(2, round(side)))
    left = min(width - side, max(0, round(cx - side / 2)))
    top = min(height - side, max(0, round(cy - side / 2)))
    return (left, top, left + side, top + side)


def pose_angle(logits):
    scores = np.exp(logits.ravel() - logits.max())
    return float(scores @ np.arange(scores.size) / scores.sum() * 3 - 97.5)


def rotation(pitch, yaw, roll):
    x, y, z = np.radians([pitch, yaw, roll])
    cx, cy, cz = np.cos([x, y, z])
    sx, sy, sz = np.sin([x, y, z])
    # Transposed Z-Y-X rotation for LivePortrait's row-vector keypoints.
    return np.array(
        [
            [cz * cy, sz * cy, -sy],
            [cz * sy * sx - sz * cx, sz * sy * sx + cz * cx, cy * sx],
            [cz * sy * cx + sz * sx, sz * sy * cx - cz * sx, cy * cx],
        ],
        dtype=np.float32,
    )


class Portrait:
    def __init__(self, image, crop, announce):
        folder = ensure_portrait_models(announce)
        self.image = image
        if crop == "auto":
            self.box = face_box(image, session(folder, DETECTOR))
        else:
            self.box = square_box(
                image.size, image.width / 2, image.height / 2, min(image.size)
            )
        face = image.crop(self.box)
        tensor = (
            np.asarray(
                face.resize((256, 256), Image.Resampling.LANCZOS), dtype=np.float32
            ).transpose(2, 0, 1)[None]
            / 255
        )
        self.feature = session(folder, "appearance_feature_extractor").run(
            None, {"img": tensor}
        )[0]
        motion = session(folder, "motion_extractor")
        outputs = dict(
            zip(
                [o.name for o in motion.get_outputs()],
                motion.run(None, {"img": tensor}),
                strict=True,
            )
        )
        self.angles = [pose_angle(outputs[k]) for k in ("pitch", "yaw", "roll")]
        self.canonical = outputs["kp"].reshape(1, -1, 3)
        self.expression = outputs["exp"].reshape(1, -1, 3)
        self.scale = float(outputs["scale"].item())
        self.shift = outputs["t"].copy()
        self.shift[:, 2] = 0
        self.source = self.keypoints(0, 0, 0)
        eye = session(folder, "stitching_eye")

        def eye_delta(target):
            values = np.concatenate(
                (
                    self.source.reshape(1, -1),
                    np.array([[0.35, 0.35, target]], dtype=np.float32),
                ),
                axis=1,
            )
            return eye.run(None, {"input": values})[0].reshape(self.source.shape)

        self.blink = eye_delta(0) - eye_delta(0.35)
        self.stitch = session(folder, "stitching")
        self.warp = session(folder, "warping_spade")
        self.neutral = self.decode(self.source)
        self.original = np.asarray(
            face.resize((512, 512), Image.Resampling.LANCZOS), dtype=np.float32
        )
        # Feather the crop boundary, keeping shoulders and the surrounding photograph steady.
        axis = np.linspace(-1, 1, 512, dtype=np.float32)
        edge = np.maximum(np.abs(axis[:, None]), np.abs(axis[None, :]))
        self.feather = Image.fromarray(
            (np.clip((1 - edge) / 0.22, 0, 1) ** 2 * 255).astype(np.uint8)
        ).resize(face.size, Image.Resampling.BILINEAR)

    def keypoints(self, pitch, yaw, roll):
        angles = np.asarray(self.angles) + [pitch, yaw, roll]
        return (
            self.scale * (self.canonical @ rotation(*angles) + self.expression)
            + self.shift[:, None]
        )

    def decode(self, target):
        feed = {
            "feature_3d": self.feature,
            "kp_driving": target,
            "kp_source": self.source,
        }
        result = self.warp.run(["out"], feed)[0][0].transpose(1, 2, 0)
        return np.clip(result, 0, 1) * 255

    def stitch_delta(self, target):
        pair = np.concatenate(
            (self.source.reshape(1, -1), target.reshape(1, -1)), axis=1
        )
        raw = self.stitch.run(None, {"input": pair})[0]
        delta = raw[:, :-2].reshape(self.source.shape).copy()
        delta[..., :2] += raw[:, None, -2:]
        return delta

    def frame(self, phase):
        if phase == 0:
            return self.image.copy()
        turn = math.sin(math.tau * phase)
        blink = math.exp(-0.5 * ((phase - 0.38) / 0.027) ** 2)
        target = self.keypoints(
            2.4 * math.sin(2 * math.tau * phase), 13 * turn, 1.3 * turn
        )
        target += self.blink * blink
        target += self.stitch_delta(target) - self.stitch_delta(self.source)
        generated = self.decode(target)
        # Preserve the source texture at rest and let the decoder supply newly exposed detail.
        movement = min(1, abs(turn) * 2.2 + blink)
        detail = (self.original - self.neutral) * (1 - 0.83 * movement)
        patch = Image.fromarray(np.clip(generated + detail, 0, 255).astype(np.uint8))
        result = self.image.copy()
        result.paste(
            patch.resize(self.feather.size, Image.Resampling.LANCZOS),
            self.box,
            self.feather,
        )
        return result
