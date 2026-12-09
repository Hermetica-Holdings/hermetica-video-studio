import json
import wave
from io import BytesIO

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from hermetica_video import illustrator
from hermetica_video.project import ASSETS, Project, catalogue, digest, lines, subtitles
from hermetica_video.render import render, storyboard, user_media
from hermetica_video.studio import create_app
from hermetica_video.visuals import prepare_photo, scene_art
from hermetica_video.voice import RATE, narrate


def test_long_script_and_subtitles_keep_every_passage(tmp_path):
    paragraphs = [
        f"Passage {n} remembers the river and the village." for n in range(200)
    ]
    script = "\n\n".join(paragraphs)

    def synthetic_voice(_text, **_kwargs):
        return np.zeros(RATE * 3, dtype="float32"), RATE

    timing, length = narrate(
        Project("Long film", script),
        tmp_path / "voice.wav",
        lambda *_: None,
        synthetic_voice,
    )
    assert length > 600 and len(timing) == 200
    assert [v["text"] for v in timing] == paragraphs and paragraphs[-1] in subtitles(
        timing
    )
    with wave.open(str(tmp_path / "voice.wav")) as f:
        assert f.getnframes() == round(length * RATE)


def test_photo_per_paragraph_and_exact_last_frame(tmp_path):
    pics = []
    for n in (1, 2):
        file = tmp_path / f"picture-{n}.png"
        Image.new("RGB", (30, 40), (n * 80, 20, 32)).save(file)
        pics.append(file)
    uploaded = user_media(pics)
    project = Project("Film", "Before.\n\nAfter.", "photos")
    timing = [
        {"paragraph": 0, "text": "Before.", "start": 0.8, "end": 3.5},
        {"paragraph": 1, "text": "After.", "start": 4, "end": 6.5},
    ]
    shots = storyboard(project, timing, 7.25, uploaded)
    assert [(s.start, s.end, s.media["sha256"]) for s in shots] == [
        (0, 96, digest(pics[0])),
        (96, 174, digest(pics[1])),
    ]


def test_long_paragraph_split_preserves_words():
    s = ("A working sentence without convenient punctuation " * 75).strip()
    assert " ".join(x.text for x in lines(s)) == s
    assert max(len(x.text) for x in lines(s)) <= 280


def test_reject_invalid_settings_and_existing_output(tmp_path):
    with pytest.raises(ValueError):
        Project("Film", "  ").validate()
    with pytest.raises(ValueError):
        Project("Film", "Read me.", speed=-1).validate()
    with pytest.raises(FileExistsError):
        render(Project("Film", "Read me."), [], tmp_path)


def test_original_art_is_reproducible_and_changes_with_prompt():
    a = scene_art("a river", (320, 180))
    b = scene_art("a river", (320, 180))
    c = scene_art("a pottery figure", (320, 180))
    assert a.tobytes() == b.tobytes() and a.tobytes() != c.tobytes()


def test_photo_preserves_orientation_and_heic(tmp_path):
    exif = Image.Exif()
    exif[274] = 6
    rotated = tmp_path / "camera.jpg"
    Image.new("RGB", (32, 16), (88, 42, 11)).save(rotated, exif=exif)
    photo = tmp_path / "camera.heic"
    Image.new("RGB", (64, 48), (67, 55, 25)).save(photo, format="HEIF")
    assert len(user_media([rotated, photo])) == 2
    assert prepare_photo(photo, (320, 180)).size == (320, 180)


def test_media_catalogue_hashes_and_open_licences():
    items = catalogue()
    assert len(items) >= 5 and {"photo", "video"} == {x["kind"] for x in items}
    for x in items:
        assert (
            digest(ASSETS / x["file"]) == x["sha256"]
            and x["license"] in {"CC0-1.0", "CC-BY-4.0"}
            and x["source"].startswith("https://")
        )


def test_optional_illustrator_validates_model_output(monkeypatch):
    monkeypatch.setattr(illustrator, "local_model", lambda name: name)
    layer = {
        "subject": "vessel",
        "placement": "center",
        "depth": "near",
        "color": "copper",
    }
    monkeypatch.setattr(
        illustrator, "request", lambda *_: {"response": json.dumps({"layers": [layer]})}
    )
    assert illustrator.model_plate(
        "A copper vessel", (320, 180), "", "example"
    ).size == (320, 180)
    monkeypatch.setattr(illustrator, "request", lambda *_: {"response": "{}"})
    with pytest.raises(ValueError):
        illustrator.model_plate("A river", (320, 180), "", "example")


def test_local_web_form_and_download_paths(tmp_path):
    def quick(project, media, out, progress):
        assert project.script == "This is the whole script."
        assert len(media) == 1 and media[0].name == "001.png"
        out.mkdir()
        (out / "film.mp4").write_bytes(b"local-test-fixture")
        progress("Test render", 0.7)
        return {"duration_seconds": 5}

    resource = BytesIO()
    Image.new("RGB", (48, 36)).save(resource, format="PNG")
    data = resource.getvalue()
    import time

    with TestClient(create_app(tmp_path, quick)) as client:
        assert client.get("/").status_code == 200
        assert client.get("/api/studio").json()["demo"]["script"]
        form = {
            "title": "Web film",
            "script": "This is the whole script.",
            "style": "photos",
        }
        assert (
            client.post(
                "/api/jobs", data=form, headers={"Origin": "https://elsewhere.invalid"}
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/api/jobs",
                data=form,
                files={"media": ("fake.mp4", b"not a movie", "video/mp4")},
            ).status_code
            == 422
        )
        result = client.post(
            "/api/jobs", data=form, files={"media": ("picture.png", data, "image/png")}
        )
        assert result.status_code == 202
        job = result.json()["id"]
        for _ in range(70):
            state = client.get("/api/jobs/" + job).json()
            if state["state"] == "done":
                break
            time.sleep(0.03)
        assert (
            state["state"] == "done"
            and client.get(f"/api/jobs/{job}/files/film").content
            == b"local-test-fixture"
        )
        assert client.get(f"/api/jobs/{job}/files/input").status_code == 404
        assert client.get("/api/jobs/not-an-id").status_code == 404
