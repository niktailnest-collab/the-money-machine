"""studio/upload.py through a fake Zapier: a retry after any failure never puts the same video on YouTube twice."""
import json
import os
import time

import pytest

from studio import upload as U
from studio import variety, zapier

SLUG = "typingmind"


class FakeYouTube:
    def __init__(self):
        self.uploads, self.labels = [], []
        self.fail_upload = set()   # titles whose upload call fails (before any id)
        self.fail_labels = set()   # video ids whose labelling fails

    def write(self, action, tool_name, params):
        if any(t in params["title"] for t in self.fail_upload):
            raise RuntimeError("Zapier: 502")
        self.uploads.append(params["title"])
        return {"results": [{"id": f"vid{len(self.uploads)}"}]}

    def api(self, method, url, query=None, body=None):
        if body["id"] in self.fail_labels:
            raise RuntimeError("YouTube via Zapier: HTTP 500")
        self.labels.append(body["id"])


@pytest.fixture
def yt(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    (root / "data").mkdir(parents=True)
    (root / "episodes" / SLUG).mkdir(parents=True)
    (root / "data" / "settings.json").write_text(json.dumps({"youtube_audit_passed": False}))
    (root / "data" / "videos.json").write_text(json.dumps({"videos": [{"slug": SLUG, "kind": "long"}]}))
    (root / "episodes" / SLUG / "storyboard.json").write_text(json.dumps(
        {"title": "The Weekend App", "film": "weekend_app", "subject": "Tony Dinh / TypingMind",
         "trailer": {"hook": "He built it in a weekend"}, "recipe": {}}))
    film = tmp_path / "film"
    film.mkdir()
    (film / "description.txt").write_text("TITLE\nThe Weekend App\n\nDESCRIPTION\nA true story.\n")
    for f in ("weekend_app.mp4", "weekend_app_trailer_short.mp4", "thumbnail.png"):
        (film / f).write_bytes(b"x")
    f = FakeYouTube()
    monkeypatch.setattr(U, "ROOT", str(root))
    monkeypatch.setattr(variety, "LEDGER", str(root / "data" / "videos.json"))
    monkeypatch.setenv("ZAPIER_MCP_URL", "https://zapier.invalid/mcp")
    monkeypatch.setattr(zapier, "public_url", lambda path, tag=None: "https://files.invalid/" + os.path.basename(path))
    monkeypatch.setattr(zapier, "_write", f.write)
    monkeypatch.setattr(zapier, "youtube_api", f.api)
    monkeypatch.setattr(zapier, "youtube_read", lambda url: {"items": [{"status": {"containsSyntheticMedia": True}}]})
    monkeypatch.setattr(time, "sleep", lambda s: None)
    f.root, f.film = root, str(film)
    f.run = lambda: U.main(SLUG, str(film))  # one film_upload.yml run (upload.json is kept between runs)
    return f


def test_clean_upload(yt):
    out = yt.run()
    assert yt.uploads == ["The Weekend App", "He built it in a weekend #shorts"]
    assert out["film_id"] == "vid1" and out["short_id"] == "vid2"
    led = json.load(open(yt.root / "data" / "videos.json"))
    assert led["videos"][0]["youtube_id"] == "vid1"
    assert any(v["slug"] == SLUG + "-trailer" for v in led["videos"])


def test_labels_fail_after_film_id_never_uploads_twice(yt):
    yt.fail_labels = {"vid1"}
    with pytest.raises(RuntimeError):
        yt.run()
    assert yt.uploads == ["The Weekend App"]
    saved = json.load(open(yt.root / "episodes" / SLUG / "upload.json"))
    assert saved["film_id"] == "vid1" and saved["film_id_labels_pending"]
    with pytest.raises(RuntimeError):  # labels still failing on the next run: still no second film
        yt.run()
    yt.fail_labels = set()
    out = yt.run()
    assert yt.uploads.count("The Weekend App") == 1
    assert out["film_id"] == "vid1" and "film_id_labels_pending" not in out
    assert "vid1" in yt.labels


def test_short_labels_fail_never_uploads_either_twice(yt):
    yt.fail_labels = {"vid2"}
    with pytest.raises(RuntimeError):
        yt.run()
    yt.fail_labels = set()
    out = yt.run()
    assert yt.uploads == ["The Weekend App", "He built it in a weekend #shorts"]
    assert out["short_id"] == "vid2" and "short_id_labels_pending" not in out


def test_short_upload_fails_before_id_retry_uploads_only_the_short(yt):
    yt.fail_upload = {"#shorts"}
    with pytest.raises(RuntimeError):
        yt.run()
    yt.fail_upload = set()
    out = yt.run()
    assert yt.uploads == ["The Weekend App", "He built it in a weekend #shorts"]
    assert out["film_id"] == "vid1" and out["short_id"] == "vid2"


def test_held_film_is_never_uploaded(yt):
    (yt.root / "data" / "videos.json").write_text(json.dumps({"videos": [{"slug": SLUG, "hold": "owner said no"}]}))
    with pytest.raises(SystemExit):
        yt.run()
    assert yt.uploads == []
