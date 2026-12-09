"""Create a complete synchronized film and a YouTube upload package."""

import hashlib
import json
import math
import os
import shutil
import subprocess
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory

import imageio_ffmpeg
from PIL import Image

from .project import (
    ASSETS,
    FPS,
    PHOTO_TYPES,
    SIZES,
    VIDEO_TYPES,
    catalogue,
    digest,
    subtitle_cues,
    subtitles,
)
from .sound import score
from .visuals import prepare_photo, scene_art, theme_for, title_card
from .voice import narrate


@dataclass(frozen=True)
class Shot:
    start: int
    end: int
    text: str
    media: dict


def run_ffmpeg(arguments, cwd):
    command = [
        imageio_ffmpeg.get_ffmpeg_exe(),
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-filter_complex_threads",
        "2",
        "-filter_threads",
        "2",
        *arguments,
    ]
    result = subprocess.run(
        command, check=False, cwd=cwd, capture_output=True, text=True
    )
    if result.returncode:
        raise RuntimeError(
            "FFmpeg could not finish this render. " + result.stderr[-900:].strip()
        )


def user_media(paths):
    result = []
    for path in map(Path, paths):
        path = path.resolve(strict=True)
        if path.suffix.lower() not in PHOTO_TYPES | VIDEO_TYPES:
            raise ValueError(f"Unsupported media type for {path.name}.")
        kind = "photo" if path.suffix.lower() in PHOTO_TYPES else "video"
        if kind == "photo":
            with Image.open(path) as image:
                if image.width * image.height > 90_000_000:
                    raise ValueError(f"Resize {path.name} to under 90 megapixels.")
                image.verify()
        else:
            with path.open("rb") as stream:
                header = stream.read(16)
            is_webm = path.suffix.lower() == ".webm" and header.startswith(
                bytes.fromhex("1a45dfa3")
            )
            is_movie = path.suffix.lower() != ".webm" and header[4:8] in {
                b"ftyp",
                b"wide",
                b"free",
                b"mdat",
                b"moov",
            }
            if not (is_movie or is_webm):
                raise ValueError(f"{path.name} is not a recognised movie container.")
        result.append(
            {
                "id": f"upload-{len(result) + 1}",
                "kind": kind,
                "file": path,
                "credit": "",
                "title": path.name,
                "license": "user-supplied",
                "sha256": digest(path),
            }
        )
    return result


def storyboard(project, timings, seconds, uploads):
    frames = math.ceil(seconds * FPS)
    paragraphs = sorted({item["paragraph"] for item in timings})
    if uploads and len(uploads) == len(paragraphs) and project.style != "illustrated":
        bounds = (
            [0]
            + [
                round(next(t["start"] for t in timings if t["paragraph"] == p) * FPS)
                for p in paragraphs[1:]
            ]
            + [frames]
        )
    else:
        count = max(
            math.ceil(seconds / 7.8),
            len(uploads) if project.style != "illustrated" else 0,
            1,
        )
        if count > frames:
            raise ValueError(
                "There are more photographs than video frames. Use fewer photos or a longer script."
            )
        ends = [round(p["end"] * FPS) for p in timings]
        bounds = [0]
        for i in range(1, count):
            target = round(frames * i / count)
            best = min(ends, key=lambda e: abs(e - target))
            edge = best if abs(best - target) < FPS * 1.15 else target
            bounds.append(min(frames - (count - i), max(bounds[-1] + 1, edge)))
        bounds.append(frames)
    library = {
        item["id"]: {**item, "file": ASSETS / item["file"]} for item in catalogue()
    }
    art = {
        "id": "generated",
        "kind": "illustration",
        "credit": "",
        "license": "original",
        "title": "Original illustration",
    }
    result = []
    for n, (start, end) in enumerate(pairwise(bounds)):
        line = (
            " ".join(
                p["text"]
                for p in timings
                if p["end"] > start / FPS and p["start"] < end / FPS
            )
            or timings[-1]["text"]
        )
        if uploads and project.style != "illustrated":
            source = uploads[n % len(uploads)]
        elif project.style == "illustrated":
            source = art
        elif project.style == "photos":
            photos = [item for item in library.values() if item["kind"] == "photo"]
            source = photos[n % len(photos)]
        else:
            theme = theme_for(line)
            sets = {
                "clay": ("stele", "workshop", "statue"),
                "river": ("bridge", "seine", "river"),
                "town": ("village", "neighbours", "garden"),
                "paper": ("tablet", "workshop", "neighbours"),
                "sky": ("stars", "dusk", "seine"),
                "abstract": ("workshop", "village", "garden"),
            }
            if n == 0:
                source = library["dusk"]
            elif n == len(bounds) - 2:
                source = library["stars"]
            elif n % 6 == 4:
                source = art
            else:
                choices = sets[theme]
                seen = [s.media["id"] for s in result]
                choice = min(choices, key=lambda k: (seen[-1:] == [k], seen.count(k)))
                source = library[choice]
        result.append(Shot(start, end, line, source))
    return result


def ass_time(seconds):
    cs = round(seconds * 100)
    return f"{cs // 360000}:{cs // 6000 % 60:02}:{cs // 100 % 60:02}.{cs % 100:02}"


def ass_escape(s):
    return (
        s.replace("\\", "\\\\")
        .replace("{", "\\{")
        .replace("}", "\\}")
        .replace("\n", r"\N")
    )


def shot_subtitles(shot, cues, size, burn):
    w, h = size
    edge = round(0.045 * w)
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Caption,DM Sans,{round(h * 0.046)},&H00FFFFFF,&H00FFFFFF,&H92201814,&H92201814,0,0,0,0,100,100,0,0,3,2,0,2,{edge},{edge},{round(0.074 * h)},1
Style: Credit,DM Sans,{max(13, round(h * 0.024))},&H00FFFFFF,&H00FFFFFF,&H80181010,&H80181010,0,0,0,0,100,100,0,0,3,2,0,3,{edge},{edge},{round(0.025 * h)},1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    a, b = shot.start / FPS, shot.end / FPS
    events = []
    if shot.media.get("credit"):
        events.append((0, b - a, "Credit", shot.media["credit"]))
    if burn:
        events.extend(
            (max(a, x) - a, min(b, y) - a, "Caption", text)
            for x, y, text in cues
            if y > a and x < b
        )
    return header + "".join(
        f"Dialogue: 0,{ass_time(x)},{ass_time(y)},{style},,0,0,0,,{ass_escape(text)}\n"
        for x, y, style, text in events
    )


def render_shot(shot, n, project, cues, size, work, last):
    w, h = size
    count = shot.end - shot.start
    plate = work / "plate.jpg"
    source = shot.media
    work_size = (
        max(2048, min(4608, round(w * 1.32))),
        max(1152, min(2592, round(h * 1.32))),
    )
    if source["kind"] == "video":
        demuxer = (
            "matroska" if Path(source["file"]).suffix.lower() == ".webm" else "mov"
        )
        inputs = [
            "-stream_loop",
            "-1",
            "-protocol_whitelist",
            "file,pipe",
            "-f",
            demuxer,
            "-i",
            str(source["file"]),
        ]
        movement = (
            f"fps={FPS},scale={w}:{h}:force_original_aspect_ratio=increase"
            f":out_range=tv:out_color_matrix=bt709,crop={w}:{h},setsar=1"
        )
    else:
        if source["kind"] == "photo":
            picture = prepare_photo(source["file"], work_size)
        elif project.illustrator_model:
            from .illustrator import model_plate

            picture = model_plate(
                shot.text, work_size, project.prompt, project.illustrator_model
            )
        else:
            from .motifs import compose

            picture = (
                compose(shot.text, work_size, project.prompt)
                if project.prompt
                else scene_art(shot.text, work_size)
            )
        picture.save(plate, quality=94, subsampling=0)
        inputs = ["-i", str(plate)]
        zoom = (
            f"1.025+0.052*(0.5-0.5*cos(PI*on/{max(1, count - 1)}))"
            if n % 2 == 0
            else f"1.077-0.052*(0.5-0.5*cos(PI*on/{max(1, count - 1)}))"
        )
        # Normalize the full-range JPEG before camera moves, overlays and cut points.
        movement = (
            "scale=iw:ih:in_range=pc:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,"
            f"format=yuv420p,zoompan=z='{zoom}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2'"
            f":d={count}:s={w}x{h}:fps={FPS},setsar=1"
        )
    graph = f"[0:v]{movement},format=yuv420p[base];"
    if n == 0:
        banner = work / "title.png"
        title_card(project.title, size).save(banner)
        inputs += ["-loop", "1", "-framerate", str(FPS), "-i", str(banner)]
        visible = max(0.65, min(4.6, count / FPS - 0.2))
        graph += f"[1:v]format=rgba,fade=t=out:st={max(0, visible - 0.55):.3f}:d=0.55:alpha=1[title];[base][title]overlay=shortest=1[decor];"
    else:
        graph += "[base]null[decor];"
    subfile = work / "shot.ass"
    subfile.write_text(
        shot_subtitles(shot, cues, size, project.captions), encoding="utf-8"
    )
    endfade = f",fade=t=out:st={max(0, count / FPS - 0.50):.3f}:d=0.50" if last else ""
    graph += (
        f"[decor]subtitles=shot.ass:fontsdir=fonts{endfade},format=yuv420p,"
        "setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709[out]"
    )
    target = f"shot-{n:05d}.mp4"
    run_ffmpeg(
        [
            *inputs,
            "-filter_complex",
            graph,
            "-map",
            "[out]",
            "-an",
            "-frames:v",
            str(count),
            "-c:v",
            "libx264",
            "-threads",
            "2",
            "-preset",
            "veryfast",
            "-crf",
            "19",
            "-profile:v",
            "high",
            "-pix_fmt",
            "yuv420p",
            "-color_range",
            "tv",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-colorspace",
            "bt709",
            "-video_track_timescale",
            "24000",
            target,
        ],
        work,
    )
    return target


def render(project, media, output, progress=lambda *_: None, *, synthesizer=None):
    project.validate()
    uploads = user_media(media)
    if uploads and project.style == "illustrated":
        raise ValueError(
            "Choose Photo essay or Archive cinema to use your uploaded media."
        )
    output = Path(output).expanduser().resolve()
    if output.exists():
        raise FileExistsError("Choose a new output folder so an existing film is kept.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".hermetica-film-", dir=output.parent) as temporary:
        scratch = Path(temporary)
        final = scratch / "complete"
        final.mkdir()
        work = scratch / "frames"
        work.mkdir()
        shutil.copytree(ASSETS / "fonts", work / "fonts")
        photos = [item for item in uploads if item["kind"] == "photo"]
        if project.photo_motion != "camera" and photos:
            from .motion import animate_photo

            clip_quality = "1080p" if project.quality == "2160p" else project.quality
            for index, item in enumerate(photos):
                clip = work / (item["id"] + "-animated.mp4")

                def report_motion(message, fraction, position=index):
                    progress(
                        f"Photo {position + 1} of {len(photos)} · {message}",
                        0.25 * (position + fraction) / len(photos),
                    )

                animate_photo(
                    item["file"],
                    clip,
                    mode=project.photo_motion,
                    quality=clip_quality,
                    progress=report_motion,
                )
                item.update(
                    file=clip,
                    kind="video",
                    original_kind="photo",
                    motion=project.photo_motion,
                    clip_sha256=digest(clip),
                )
            previous_progress = progress

            def progress(message, fraction):
                previous_progress(message, 0.25 + 0.75 * fraction)

        progress("Preparing local narration", 0.01)
        timings, seconds = narrate(project, work / "voice.wav", progress, synthesizer)
        shots = storyboard(project, timings, seconds, uploads)
        size = SIZES[project.quality]
        cues = subtitle_cues(timings)
        duration = shots[-1].end / FPS
        (final / "captions.srt").write_text(subtitles(timings), encoding="utf-8")
        listing = []
        for i, shot in enumerate(shots):
            progress(
                f"Rendering shot {i + 1} of {len(shots)}", 0.43 + 0.46 * i / len(shots)
            )
            name = render_shot(shot, i, project, cues, size, work, i == len(shots) - 1)
            listing.extend(
                [f"file '{name}'", f"duration {(shot.end - shot.start) / FPS:.9f}"]
            )
        (work / "edit.ffconcat").write_text(
            "ffconcat version 1.0\n" + "\n".join(listing) + "\n", encoding="utf-8"
        )
        progress("Mixing narration and mastering the MP4", 0.9)
        seed = int.from_bytes(
            hashlib.sha256(project.title.encode()).digest()[:4], "big"
        )
        args = ["-f", "concat", "-safe", "1", "-i", "edit.ffconcat", "-i", "voice.wav"]
        if project.music:
            score(work / "score.wav", duration, seed)
            args += ["-i", "score.wav"]
            sound = "[1:a]aformat=channel_layouts=stereo[voice];[voice][2:a]amix=inputs=2:duration=longest:normalize=0"
        else:
            sound = "[1:a]aformat=channel_layouts=stereo"
        subs = 3 if project.music else 2
        args += [
            "-i",
            str(final / "captions.srt"),
            "-filter_complex",
            sound + ",loudnorm=I=-16:TP=-1.5:LRA=8,aresample=48000[a]",
            "-map",
            "0:v:0",
            "-map",
            "[a]",
            "-map",
            f"{subs}:0",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-b:a",
            "256k",
            "-c:s",
            "mov_text",
            "-metadata:s:s:0",
            "language=eng",
            "-metadata",
            "title=" + project.title,
            "-movflags",
            "+faststart",
            "-t",
            f"{duration:.8f}",
            str(final / "film.mp4"),
        ]
        run_ffmpeg(args, work)
        run_ffmpeg(
            [
                "-ss",
                str(min(1.2, duration / 2)),
                "-i",
                str(final / "film.mp4"),
                "-frames:v",
                "1",
                "-q:v",
                "2",
                str(final / "poster.jpg"),
            ],
            work,
        )
        sources = {s.media["id"]: s.media for s in shots}
        credits = [
            f"{item['title']} — {item['credit']}. {item['license']}. {item['source']}"
            for item in sources.values()
            if item.get("source")
        ]
        licenses = []
        if any(value["license"] == "CC-BY-4.0" for value in sources.values()):
            licenses.append(
                "CC BY 4.0: https://creativecommons.org/licenses/by/4.0/ . Archive footage was excerpted, resized and edited."
            )
        if any(value["license"] == "CC0-1.0" for value in sources.values()):
            licenses.append(
                "CC0: https://creativecommons.org/publicdomain/zero/1.0/ . Museum photographs were resized and reframed."
            )
        description = [project.title, "", *credits, *licenses]
        if project.music:
            description.append(
                "Original synthesized score made with Hermetica Video Studio."
            )
        description.extend(
            [
                "Narration synthesized locally with Kokoro-82M.",
                "Edited with Hermetica Video Studio.",
            ]
        )
        (final / "youtube-description.txt").write_text(
            "\n".join(description) + "\n", encoding="utf-8"
        )
        (final / "transcript.txt").write_text(
            project.script.rstrip() + "\n", encoding="utf-8"
        )
        details = {
            "title": project.title,
            "duration_seconds": duration,
            "width": size[0],
            "height": size[1],
            "fps": FPS,
            "voice": project.voice,
            "speed": project.speed,
            "style": project.style,
            "photo_motion": project.photo_motion,
            "words": len(project.script.split()),
            "timings": timings,
            "shots": [
                {
                    "from_frame": s.start,
                    "to_frame": s.end,
                    "source": s.media["id"],
                    "text": s.text,
                }
                for s in shots
            ],
            "sources": [
                {k: v for k, v in entry.items() if k != "file"}
                for entry in sources.values()
            ],
            "sha256": digest(final / "film.mp4"),
        }
        (final / "production.json").write_text(
            json.dumps(details, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        if output.exists():
            raise FileExistsError("That output folder already exists.")
        os.rename(final, output)
    progress("Film ready", 1)
    return details
