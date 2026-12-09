import time
from io import BytesIO

import av
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from hermetica_video.motion import (
    animate_photo,
    brush_frames,
    validate_motion,
    water_frames,
)
from hermetica_video.project import ASSETS, digest
from hermetica_video.studio import create_app


def texture():
    return Image.fromarray(
        np.random.default_rng(14).integers(0, 255, (96, 140, 3), dtype=np.uint8)
    )


def test_motion_field_preserves_the_shore_and_area_outside_the_brush():
    im = texture()
    first, _, water, _ = list(water_frames(im, 4, 0.5))
    a, b = np.asarray(im), np.asarray(water)
    np.testing.assert_array_equal(first, im)
    np.testing.assert_array_equal(a[:48], b[:48])
    assert np.abs(a[60:].astype(float) - b[60:]).mean() > 1
    _, _, brush, _ = list(brush_frames(im, 4, (0.47, 0.45, 0.56, 0.47, 0.24)))
    b = np.asarray(brush)
    np.testing.assert_array_equal(a[:15], b[:15])
    np.testing.assert_array_equal(a[:, :36], b[:, :36])
    assert np.abs(a[37:54, 65:82].astype(float) - b[37:54, 65:82]).mean() > 8


@pytest.mark.parametrize(
    "overrides",
    [
        {"mode": "other"},
        {"seconds": 0},
        {"waterline": float("nan")},
        {"crop": "side"},
        {"quality": "4k"},
        {"mode": "brush", "brush": (0.4, 0.4, 0.4, 0.4, 0.2)},
        {"brush": [0.2]},
    ],
)
def test_invalid_motion_settings(overrides):
    settings = {
        "mode": "water",
        "seconds": 4,
        "crop": "auto",
        "waterline": 0.5,
        "quality": "preview",
    }
    with pytest.raises(ValueError):
        validate_motion(**(settings | overrides))


def test_standalone_browser_job_survives_reload_and_exports_offline(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("HERMETICA_VIDEO_MODELS", str(tmp_path / "unused-models"))
    src = ASSETS / "media/seine.jpg"
    template = {
        "motion": "water",
        "quality": "preview",
        "seconds": "2",
        "waterline": "0.58",
    }
    with TestClient(create_app(tmp_path / "library")) as client:
        files = {"photo": ("river.jpg", src.read_bytes(), "image/jpeg")}
        assert client.post("/api/animations", data=template).status_code == 422
        assert (
            client.post(
                "/api/animations", data=template | {"waterline": "1.2"}, files=files
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/animations",
                data=template,
                files={"photo": ("broken.jpg", b"invalid", "image/jpeg")},
            ).status_code
            == 422
        )
        response = client.post("/api/animations", data=template, files=files)
        assert response.status_code == 202
        address = "/api/jobs/" + response.json()["id"]
        for _ in range(400):
            state = client.get(address).json()
            if state["state"] in {"done", "error"}:
                break
            time.sleep(0.05)
        assert state["state"] == "done", state
    with TestClient(create_app(tmp_path / "library")) as client:
        assert client.get(address).json()["state"] == "done"
        receipt = client.get(address + "/files/receipt").json()
        assert (
            receipt["source_sha256"] == digest(src) and receipt["duration_seconds"] == 2
        )
        output = client.get(address + "/files/animation")
        with av.open(BytesIO(output.content)) as movie:
            assert movie.streams.video[0].average_rate == 24 and not movie.streams.audio
            assert (movie.streams.video[0].width, movie.streams.video[0].height) == (
                854,
                480,
            )
            assert sum(1 for _ in movie.decode(video=0)) == 48
        assert client.get(address + "/files/source").status_code == 404
    assert not (tmp_path / "unused-models").exists()


def test_existing_animation_is_preserved(tmp_path):
    target = tmp_path / "film.mp4"
    target.write_bytes(b"previous work")
    with pytest.raises(ValueError, match="new .mp4"):
        animate_photo(ASSETS / "media/river.jpg", target, mode="water")
    assert target.read_bytes() == b"previous work"
