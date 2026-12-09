"""A local-only editor. Uploaded files and rendered films stay in the selected directory."""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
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
    PHOTO_TYPES,
    STYLES,
    VIDEO_TYPES,
    VOICES,
    Project,
    demo_script,
)
from .render import render, user_media

FILES = {
    "film": "film.mp4",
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

    def work(folder, project, uploads):
        def report(message, progress):
            status(
                folder, {"state": "rendering", "message": message, "progress": progress}
            )

        try:
            details = renderer(project, uploads, folder / "output", report)
            status(
                folder,
                {
                    "state": "done",
                    "message": "Film ready",
                    "progress": 1,
                    "duration": details["duration_seconds"],
                },
            )
        except Exception as exc:  # noqa: BLE001 -- surface any background render failure to its owner.
            status(folder, {"state": "error", "message": str(exc), "progress": 0})
        finally:
            with lock:
                active.discard(folder.name)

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
                    if not isinstance(entry, UploadFile):
                        raise TypeError("Choose a local photo or video.")
                    suffix = Path(entry.filename or "").suffix.lower()
                    if suffix not in PHOTO_TYPES | VIDEO_TYPES:
                        raise ValueError(
                            "Use JPEG, HEIC, PNG, WebP, TIFF, MP4, MOV or WebM."
                        )
                    dest = inputs / f"{i + 1:03d}{suffix}"
                    count = 0
                    with dest.open("wb") as stream:
                        while part := await entry.read(1024 * 1024):
                            count += len(part)
                            if count > 512 * 1024 * 1024:
                                raise ValueError(
                                    "Use media files smaller than 512 MB each."
                                )
                            stream.write(part)
                    uploads.append(dest)
                user_media(uploads)
            status(
                folder,
                {"state": "queued", "message": "In the render queue", "progress": 0},
            )
            with lock:
                active.add(identifier)
            pool.submit(work, folder, project, uploads)
            return {"id": identifier}
        except (ValueError, TypeError, OSError, Image.DecompressionBombError) as exc:
            if folder is not None:
                import shutil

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
                    "message": "Film ready",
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
