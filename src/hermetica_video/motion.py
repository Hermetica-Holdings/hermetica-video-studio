"""Render an animated subject from a still photograph into a seamless local MP4."""

import errno
import math
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory, TemporaryFile

import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

from .project import FPS, PHOTO_MOTION, PHOTO_TYPES, SIZES

MODES = {k: v for k, v in PHOTO_MOTION.items() if k != "camera"}
DEFAULT_BRUSH = (0.5, 0.5, 0.56, 0.47, 0.24)


def validate_motion(mode, seconds, crop, waterline, quality, brush=DEFAULT_BRUSH):
    if mode not in MODES:
        raise ValueError("Choose a listed animation.")
    if not isinstance(seconds, int) or not 2 <= seconds <= 12:
        raise ValueError("Choose a clip length from 2 to 12 seconds.")
    if crop not in {"auto", "center"}:
        raise ValueError("Choose automatic face detection or a centre crop.")
    if not math.isfinite(waterline) or not 0.05 <= waterline <= 0.95:
        raise ValueError("Set the waterline between 5% and 95% of the photo height.")
    if quality not in {"preview", "720p", "1080p"}:
        raise ValueError("Choose 480p, 720p or 1080p for an animation.")
    if (
        not isinstance(brush, (list, tuple))
        or len(brush) != 5
        or not all(
            isinstance(v, (int, float)) and math.isfinite(v) and 0 <= v <= 1
            for v in brush
        )
        or not 0.05 <= brush[4] <= 0.5
    ):
        raise ValueError(
            "Choose a brush inside the photo with a radius from 5% to 50%."
        )
    if mode == "brush" and math.dist(brush[:2], brush[2:4]) < 0.005:
        raise ValueError(
            "Drag the brush from its starting point to a different destination."
        )


def source_photo(path, size):
    if Path(path).suffix.lower() not in PHOTO_TYPES:
        raise ValueError("Choose a still photo for image-to-video.")
    with Image.open(path) as raw:
        if raw.width * raw.height > 90_000_000:
            raise ValueError("Choose a photo under 90 megapixels.")
        image = ImageOps.exif_transpose(raw).convert("RGB")
    image.thumbnail(size, Image.Resampling.LANCZOS)
    if min(image.size) < 32:
        raise ValueError(
            "The photo must be at least 32 pixels wide and tall at the selected resolution."
        )
    return image


def canvas_for(image, size):
    """Keep the full image visible on a stationary 16:9 background."""
    fitted = ImageOps.contain(image, size, Image.Resampling.LANCZOS)
    offset = ((size[0] - fitted.width) // 2, (size[1] - fitted.height) // 2)
    bg = ImageOps.fit(
        image, (max(1, size[0] // 8), max(1, size[1] // 8)), Image.Resampling.LANCZOS
    )
    bg = (
        ImageEnhance.Brightness(bg.filter(ImageFilter.GaussianBlur(12)))
        .enhance(0.45)
        .resize(size)
    )

    def place(frame):
        frame = (
            frame.resize(fitted.size, Image.Resampling.LANCZOS)
            if frame.size != fitted.size
            else frame
        )
        if frame.size == size:
            return frame
        result = bg.copy()
        result.paste(frame, offset)
        return result

    return place


def water_frames(image, count, waterline):
    pixels = np.asarray(image)
    h, w = pixels.shape[:2]
    # Animate only below the waterline. Subtract the resting displacement so the
    # first frame of every loop is the source and the shoreline remains anchored.
    start = round(h * waterline)
    y, x = np.mgrid[start:h, :w].astype(np.float32)
    depth = (y - start) / max(1, h - start)
    amplitude = np.minimum(depth * 5, 1) * (0.2 + 0.8 * depth)
    a = y / h * 45 + x / w * 5
    b = y / h * 89 - x / w * 3
    for i in range(count):
        t = math.tau * i / count
        dx = amplitude * w * 0.007 * (np.sin(a - t) - np.sin(a))
        dy = amplitude * h * 0.004 * (np.sin(b + t) - np.sin(b))
        moving = cv2.remap(
            pixels, x + dx, y + dy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101
        )
        frame = image.copy()
        frame.paste(Image.fromarray(moving), (0, start))
        yield frame


def brush_frames(image, count, brush):
    """Carry a soft, bounded region towards the arrow tip and back to rest."""
    pixels = np.asarray(image)
    w, h = image.size
    sx, sy, ex, ey, radius = brush
    dx, dy = (ex - sx) * w, (ey - sy) * h
    radius = radius * min(w, h)
    y, x = np.mgrid[:h, :w].astype(np.float32)
    for i in range(count):
        amount = (1 - math.cos(math.tau * i / count)) / 2
        ox, oy = dx * amount, dy * amount
        # Evaluate the falloff at the destination so the centre reaches the arrow tip.
        distance = ((x - sx * w - ox) ** 2 + (y - sy * h - oy) ** 2) / radius**2
        weight = np.maximum(1 - distance, 0) ** 2
        moving = cv2.remap(
            pixels,
            x - ox * weight,
            y - oy * weight,
            cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_REFLECT_101,
        )
        yield Image.fromarray(moving)


def inbetweens(a, b, count):
    """Bidirectional dense optical flow between two neural portrait keyframes."""
    left, right = np.asarray(a), np.asarray(b)
    w, h = a.size
    factor = min(1, 384 / max(w, h))
    dims = (max(32, round(w * factor)), max(32, round(h * factor)))
    small = [
        cv2.resize(
            cv2.cvtColor(im, cv2.COLOR_RGB2GRAY), dims, interpolation=cv2.INTER_AREA
        )
        for im in (left, right)
    ]
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_FAST)

    def flow(first, second):
        field = cv2.resize(dis.calc(first, second, None), (w, h))
        field *= np.array([w / dims[0], h / dims[1]], dtype=np.float32)
        return field

    forwards, backwards = flow(*small), flow(*reversed(small))
    y, x = np.mgrid[:h, :w].astype(np.float32)
    grid = np.stack((x, y), axis=-1)
    yield a
    for step in range(1, count):
        t = step / count
        first = cv2.remap(
            left,
            grid - t * forwards,
            None,
            cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_REFLECT_101,
        )
        second = cv2.remap(
            right,
            grid - (1 - t) * backwards,
            None,
            cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_REFLECT_101,
        )
        yield Image.fromarray(cv2.addWeighted(first, 1 - t, second, t, 0))


def portrait_frames(image, count, crop, progress):
    from .portrait import Portrait

    def announce(message):
        progress(message, 0.04)

    portrait = Portrait(image, crop, announce)
    box = portrait.box
    # The narrow interval around the closed-eye pose preserves a quick blink.
    phases = (0, 0.13, 0.25, 0.335, 0.38, 0.43, 0.53, 0.67, 0.77, 0.89, 1)
    marks = [round(t * count) for t in phases]
    keyframes = [image.crop(box)]
    for i, phase in enumerate(phases[1:-1], 1):
        progress(
            f"Animating portrait pose {i} of {len(phases) - 2}",
            0.08 + 0.72 * (i - 1) / (len(phases) - 2),
        )
        keyframes.append(portrait.frame(phase).crop(box))
    keyframes.append(keyframes[0])
    del portrait
    for start, end, a, b in zip(
        marks[:-1], marks[1:], keyframes[:-1], keyframes[1:], strict=True
    ):
        progress("Smoothing portrait motion", 0.8 + 0.16 * start / count)
        for patch in inbetweens(a, b, end - start):
            result = image.copy()
            result.paste(patch, box)
            yield result


def encode(frames, count, size, path):
    w, h = size
    args = [
        imageio_ffmpeg.get_ffmpeg_exe(),
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostdin",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{w}x{h}",
        "-framerate",
        str(FPS),
        "-i",
        "pipe:0",
        "-an",
        "-vf",
        "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "17",
        "-threads",
        "2",
        "-profile:v",
        "high",
        "-color_range",
        "tv",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-colorspace",
        "bt709",
        "-movflags",
        "+faststart",
        str(path),
    ]
    with (
        TemporaryFile() as log,
        subprocess.Popen(
            args, stdin=subprocess.PIPE, stderr=log, stdout=subprocess.DEVNULL
        ) as proc,
    ):
        try:
            written = 0
            for frame in frames:
                proc.stdin.write(frame.tobytes())
                written += 1
            proc.stdin.close()
            result = proc.wait()
        except BrokenPipeError:
            result = proc.wait()
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        if result or written != count:
            log.seek(0)
            raise RuntimeError(
                "The animation encoder stopped. "
                + log.read().decode(errors="replace")[-500:]
            )


def animate_photo(
    photo,
    output,
    *,
    mode="portrait",
    seconds=4,
    crop="auto",
    waterline=0.55,
    brush=DEFAULT_BRUSH,
    quality="720p",
    progress=lambda *_: None,
):
    validate_motion(mode, seconds, crop, waterline, quality, brush)
    output = Path(output).expanduser()
    if output.suffix.lower() != ".mp4" or output.exists():
        raise ValueError("Choose a new .mp4 filename for the animation.")
    size = SIZES[quality]
    image = source_photo(photo, size)
    place = canvas_for(image, size)
    count = seconds * FPS
    progress("Preparing the photograph", 0.02)
    if mode == "portrait":
        frames = portrait_frames(image, count, crop, progress)
    elif mode == "brush":
        frames = brush_frames(image, count, brush)
    else:
        frames = water_frames(image, count, waterline)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent, prefix=".photo-motion-") as temporary:
        clip = Path(temporary) / "clip.mp4"
        encode((place(frame) for frame in frames), count, size, clip)
        # A concurrent export targeting this name cannot overwrite the first result.
        try:
            os.link(clip, output)
        except OSError as exc:
            if exc.errno not in {errno.EPERM, errno.ENOTSUP, errno.ENOSYS}:
                raise
            # Some external drives do not support hard links. Reserve the name
            # exclusively, then replace that reservation on the same volume.
            with output.open("xb"):
                pass
            try:
                os.replace(clip, output)
            except OSError:
                output.unlink(missing_ok=True)
                raise
    progress("Animation ready", 1)
    return {
        "mode": mode,
        "seconds": seconds,
        "frames": count,
        "width": size[0],
        "height": size[1],
        "fps": FPS,
        **({"brush": list(brush)} if mode == "brush" else {}),
    }
