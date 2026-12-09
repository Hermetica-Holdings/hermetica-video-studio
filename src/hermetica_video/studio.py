"""A local-only editor. Uploaded files and rendered films stay in the selected directory."""

import json
import os
import shutil
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from functools import partial
from io import BytesIO
from pathlib import Path
from secrets import token_hex
from threading import Lock
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps
from starlette.datastructures import UploadFile
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .project import (
    ASSETS,
    PHOTO_MOTION,
    PHOTO_TYPES,
    STYLES,
    VIDEO_TYPES,
    VOICES,
    Project,
    demo_script,
    digest,
)
from .render import render, user_media

FILES = {
    "film": "film.mp4",
    "animation": "animation.mp4",
    "captions": "captions.srt",
    "description": "youtube-description.txt",
    "transcript": "transcript.txt",
    "receipt": "production.json",
    "poster": "poster.jpg",
}


def default_library():
    return Path(
        os.environ.get(
            "HERMETICA_VIDEO_LIBRARY", Path.home() / "Movies" / "Hermetica Video Studio"
        )
    )


def create_app(library=None, renderer=render):
    root = Path(library or default_library()).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="HermeticaRender")
    active = set()
    lock = Lock()

    @asynccontextmanager
    async def lifespan(_app):
        yield
        pool.shutdown(wait=True)

    app = FastAPI(
        title="Hermetica Video Studio", docs_url=None, redoc_url=None, lifespan=lifespan
    )
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["127.0.0.1", "localhost", "testserver", "[::1]"],
    )

    @app.middleware("http")
    async def same_origin(request, call_next):
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            origin = request.headers.get("origin")
            if origin and urlparse(origin).netloc != request.headers.get("host"):
                return JSONResponse(
                    {"detail": "Open the local editor to submit a film."},
                    status_code=403,
                )
        return await call_next(request)

    app.mount("/assets", StaticFiles(directory=ASSETS / "web"), name="web")
    app.mount("/fonts", StaticFiles(directory=ASSETS / "fonts"), name="fonts")

    @app.get("/")
    def home():
        return FileResponse(ASSETS / "web/index.html")

    @app.get("/api/studio")
    def config():
        return {
            "styles": STYLES,
            "voices": VOICES,
            "photo_motion": PHOTO_MOTION,
            "demo": {"title": "Every God Needs a Human", "script": demo_script()},
        }

    @app.post("/api/thumbnail")
    async def thumbnail(request: Request):
        async with request.form(max_files=1, max_fields=0) as form:
            upload = form.get("photo")
            if not isinstance(upload, UploadFile):
                raise HTTPException(422, "Choose a photo.")
            try:
                with Image.open(upload.file) as raw:
                    if raw.width * raw.height > 90_000_000:
                        raise ValueError()
                    reduced = ImageOps.exif_transpose(raw)
                    reduced.thumbnail((180, 120))
                    buffer = BytesIO()
                    reduced.convert("RGB").save(buffer, format="JPEG", quality=80)
            except (OSError, ValueError, Image.DecompressionBombError) as exc:
                raise HTTPException(
                    422, "The photo preview could not be read."
                ) from exc
        return Response(
            buffer.getvalue(),
            media_type="image/jpeg",
            headers={"Cache-Control": "no-store"},
        )

    def directory(identifier):
        if len(identifier) != 32 or any(
            c not in "0123456789abcdef" for c in identifier
        ):
            raise HTTPException(404, "Unknown film.")
        folder = root / identifier
        if not (folder / "status.json").is_file():
            raise HTTPException(404, "Unknown film.")
        return folder

    def status(folder, value):
        temp = folder / "status.tmp"
        temp.write_text(json.dumps(value), encoding="utf-8")
        temp.replace(folder / "status.json")

    def work(folder, operation):
        def report(message, progress):
            status(
                folder, {"state": "rendering", "message": message, "progress": progress}
            )

        try:
            details = operation(report)
            status(
                folder,
                {
                    "state": "done",
                    "message": "Animation ready"
                    if details.get("type") == "animation"
                    else "Film ready",
                    "progress": 1,
                    "duration": details["duration_seconds"],
                },
            )
        except Exception as exc:  # noqa: BLE001 -- surface any background render failure to its owner.
            status(folder, {"state": "error", "message": str(exc), "progress": 0})
        finally:
            with lock:
                active.discard(folder.name)

    def enqueue(folder, operation):
        status(
            folder, {"state": "queued", "message": "In the render queue", "progress": 0}
        )
        with lock:
            active.add(folder.name)
        try:
            pool.submit(work, folder, operation)
        except RuntimeError:
            with lock:
                active.discard(folder.name)
            raise
        return {"id": folder.name}

    async def save_upload(entry, stem, allowed):
        if not isinstance(entry, UploadFile):
            raise TypeError("Choose a local media file.")
        suffix = Path(entry.filename or "").suffix.lower()
        if suffix not in allowed:
            raise ValueError("Choose a supported photo or clip.")
        dest = stem.with_suffix(suffix)
        count = 0
        with dest.open("xb") as stream:
            while part := await entry.read(1024 * 1024):
                count += len(part)
                if count > 512 * 1024 * 1024:
                    raise ValueError("Use media files smaller than 512 MB each.")
                stream.write(part)
        return dest

    @app.post("/api/animations", status_code=202)
    async def submit_animation(request: Request):
        from .motion import DEFAULT_BRUSH, animate_photo, validate_motion

        folder = None
        try:
            async with request.form(max_files=1, max_fields=7) as form:
                options = {
                    "mode": str(form.get("motion", "portrait")),
                    "seconds": int(form.get("seconds", 4)),
                    "crop": str(form.get("crop", "auto")),
                    "waterline": float(form.get("waterline", 0.55)),
                    "quality": str(form.get("quality", "720p")),
                    "brush": json.loads(str(form["brush"]))
                    if "brush" in form
                    else DEFAULT_BRUSH,
                }
                validate_motion(**options)
                folder = root / token_hex(16)
                folder.mkdir(mode=0o700)
                source = await save_upload(
                    form.get("photo"), folder / "source", PHOTO_TYPES
                )
                user_media([source])

            def make_clip(report):
                out = folder / "output"
                out.mkdir()
                clip = out / FILES["animation"]
                details = animate_photo(source, clip, **options, progress=report)
                details.update(
                    type="animation",
                    duration_seconds=details["seconds"],
                    source_sha256=digest(source),
                    sha256=digest(clip),
                    crop=options["crop"],
                    waterline=options["waterline"],
                )
                receipt = out / "production.tmp"
                receipt.write_text(json.dumps(details, indent=2), encoding="utf-8")
                receipt.replace(out / FILES["receipt"])
                return details

            return enqueue(folder, make_clip)
        except (ValueError, TypeError, OSError, Image.DecompressionBombError) as exc:
            if folder is not None:
                shutil.rmtree(folder, ignore_errors=True)
            raise HTTPException(422, str(exc)) from exc

    @app.post("/api/jobs", status_code=202)
    async def submit(request: Request):
        folder = None
        try:
            async with request.form(
                max_files=256, max_fields=12, max_part_size=4 * 1024 * 1024
            ) as form:
                project = Project(
                    title=str(form.get("title", "")).strip(),
                    script=str(form.get("script", "")).strip(),
                    voice=str(form.get("voice", "bf_emma")),
                    speed=float(form.get("speed", 1)),
                    quality=str(form.get("quality", "1080p")),
                    style=str(form.get("style", "cinematic")),
                    music=form.get("music", "true") == "true",
                    captions=form.get("captions", "false") == "true",
                    prompt=str(form.get("prompt", "")).strip(),
                    illustrator_model=str(form.get("illustrator_model", "")).strip(),
                    photo_motion=str(form.get("photo_motion", "camera")),
                )
                project.validate()
                entries = form.getlist("media")
                if entries and project.style == "illustrated":
                    raise ValueError(
                        "Choose Photo essay or Archive cinema to use uploaded files."
                    )
                identifier = token_hex(16)
                folder = root / identifier
                folder.mkdir(mode=0o700)
                inputs = folder / "input"
                inputs.mkdir()
                uploads = []
                for i, entry in enumerate(entries):
                    uploads.append(
                        await save_upload(
                            entry, inputs / f"{i + 1:03d}", PHOTO_TYPES | VIDEO_TYPES
                        )
                    )
                user_media(uploads)
            return enqueue(
                folder, partial(renderer, project, uploads, folder / "output")
            )
        except (ValueError, TypeError, OSError, Image.DecompressionBombError) as exc:
            if folder is not None:
                shutil.rmtree(folder, ignore_errors=True)
            raise HTTPException(422, str(exc)) from exc

    @app.get("/api/jobs/{identifier}")
    def state(identifier: str):
        folder = directory(identifier)
        value = json.loads((folder / "status.json").read_text(encoding="utf-8"))
        with lock:
            running = identifier in active
        if value["state"] in {"rendering", "queued"} and not running:
            if (folder / "output/production.json").is_file():
                receipt = json.loads(
                    (folder / "output/production.json").read_text(encoding="utf-8")
                )
                return {
                    "state": "done",
                    "message": "Animation ready"
                    if receipt.get("type") == "animation"
                    else "Film ready",
                    "progress": 1,
                    "duration": receipt["duration_seconds"],
                }
            return {
                "state": "error",
                "message": "Rendering stopped when the studio closed. Submit the film again.",
                "progress": 0,
            }
        return value

    @app.get("/api/jobs/{identifier}/files/{kind}")
    def result(identifier: str, kind: str, download: bool = True):
        folder = directory(identifier)
        name = FILES.get(kind)
        if not name or not (folder / "output" / name).is_file():
            raise HTTPException(404, "This file is not ready.")
        return FileResponse(
            folder / "output" / name,
            filename=name,
            content_disposition_type="attachment" if download else "inline",
        )

    return app
