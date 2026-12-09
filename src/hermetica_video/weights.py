"""Fetch pinned model assets by digest and publish each download atomically."""

import hashlib
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen

from .project import digest


def cache_dir():
    return Path(
        os.environ.get(
            "HERMETICA_VIDEO_MODELS", Path.home() / ".cache/hermetica-video/models"
        )
    )


def verified_file(folder, name, size, checksum, url, announce):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / name
    if (
        target.is_file()
        and target.stat().st_size == size
        and digest(target) == checksum
    ):
        return target
    announce(f"Downloading {name} ({size / 1_000_000:.1f} MB)")
    temp = None
    try:
        with NamedTemporaryFile(dir=folder, delete=False) as out:
            temp = Path(out.name)
            request = Request(url, headers={"User-Agent": "Hermetica-Video-Studio/0.2"})
            with urlopen(request, timeout=90) as response:
                hasher, count = hashlib.sha256(), 0
                while block := response.read(1024 * 1024):
                    count += len(block)
                    if count > size:
                        raise ValueError(f"Unexpected size for {name}.")
                    out.write(block)
                    hasher.update(block)
        if count != size or hasher.hexdigest() != checksum:
            raise ValueError(
                f"The checksum for {name} did not match. Retry the download."
            )
        os.replace(temp, target)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    return target
