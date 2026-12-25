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

    def get(self, url, query=None):  # zapier.youtube_get: the channel's uploads list (newest first)
        if url.endswith("/channels"):
            return {"items": [{"contentDetails": {"relatedPlaylists": {"uploads": "UUx"}}}]}
        return {"items": [{"snippet": {"title": t[:100], "resourceId": {"videoId": f"vid{i}"}}}
                          for i, t in reversed(list(enumerate(self.uploads, 1)))]}

    def api(self, method, url, query=None, body=None):
        if body["id"] in self.fail_labels:
            raise RuntimeError("YouTube via Zapier: HTTP 500")
        self.labels.append(body["id"])


@pytest.fixture
def yt(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    (root / "data").mkdir(parents=True)
    (root / "episodes" / SLUG).mkdir(parents=True)
    (root / "data" / "settings.json").write_text(json.dumps({"youtube_direct_upload": False}))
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
    monkeypatch.setattr(zapier, "youtube_get", f.get)
    monkeypatch.setattr(U, "ATTEMPT_WAIT_MIN", 0)
    from studio import playlists
    monkeypatch.setattr(playlists, "FILE", str(root / "data" / "playlists.json"))
    monkeypatch.setattr(time, "sleep", lambda s: None)
    f.root, f.film = root, str(film)
    import datetime as dt
    clock = {"t": dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0)}
    monkeypatch.setattr(U, "_utc", lambda: clock["t"])

    def run(later=0):  # one film_upload.yml run, `later` minutes on (upload.json is kept between runs)
        clock["t"] += dt.timedelta(minutes=later)
        return U.main(SLUG, str(film))
    f.run = run
    return f


def test_clean_upload(yt):
    out = yt.run()
    assert yt.uploads == ["The Weekend App"] and not out.get("short_id") and out["short_upload_after"]
    out = yt.run(later=59)  # started too early (a repeated run): still not
    assert yt.uploads == ["The Weekend App"] and not out.get("short_id")
    out = yt.run(later=20)
    assert yt.uploads == ["The Weekend App", "He built it in a weekend #shorts"]
    assert out["film_id"] == "vid1" and out["short_id"] == "vid2"
    assert "short_upload_after" not in out and out["short_publish_at"] > out["public_at"]  # scheduled, a day later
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
    yt.run()
    with pytest.raises(RuntimeError):
        yt.run(later=80)
    yt.fail_labels = set()
    out = yt.run()
    assert yt.uploads == ["The Weekend App", "He built it in a weekend #shorts"]
    assert out["short_id"] == "vid2" and "short_id_labels_pending" not in out


def test_short_upload_fails_before_id_retry_uploads_only_the_short(yt):
    yt.fail_upload = {"#shorts"}
    yt.run()
    with pytest.raises(RuntimeError):
        yt.run(later=80)
    yt.fail_upload = set()
    out = yt.run()
    assert yt.uploads == ["The Weekend App", "He built it in a weekend #shorts"]
    assert out["film_id"] == "vid1" and out["short_id"] == "vid2"


def test_held_film_is_never_uploaded(yt):
    (yt.root / "data" / "videos.json").write_text(json.dumps({"videos": [{"slug": SLUG, "hold": "owner said no"}]}))
    with pytest.raises(SystemExit):
        yt.run()
    assert yt.uploads == []


def test_upload_reaches_youtube_but_zapier_times_out_is_never_uploaded_twice(yt, monkeypatch):
    """Zapier's call fails after YouTube already took the video (no id came back): the retry finds it on the
    channel and only finishes it."""
    real = yt.write

    def lost_reply(action, tool_name, params):
        real(action, tool_name, params)
        raise TimeoutError("The read operation timed out")
    yt.write = lost_reply
    monkeypatch.setattr(zapier, "_write", lambda *a: yt.write(*a))
    with pytest.raises(TimeoutError):
        yt.run()
    yt.write = real
    yt.run()
    out = yt.run(later=80)
    assert yt.uploads.count("The Weekend App") == 1
    assert out["film_id"] == "vid1" and "vid1" in yt.labels and out["short_id"] == "vid2"


def test_retry_right_after_an_unfinished_upload_waits_instead_of_uploading(yt, monkeypatch):
    yt.fail_upload = {"The Weekend App"}
    with pytest.raises(RuntimeError):
        yt.run()
    yt.fail_upload = set()
    monkeypatch.setattr(U, "ATTEMPT_WAIT_MIN", 30)
    with pytest.raises(RuntimeError, match="may still be finishing"):
        yt.run()
    assert yt.uploads == []
    monkeypatch.setattr(U, "ATTEMPT_WAIT_MIN", 0)  # (half an hour later: not on the channel -> uploaded once)
    assert yt.run()["film_id"] == "vid1" and yt.uploads.count("The Weekend App") == 1


def test_short_title_follows_the_short_that_was_made(yt):
    sbp = yt.root / "episodes" / SLUG / "storyboard.json"
    sb = json.loads(sbp.read_text())
    sb["short"] = {"hook": "She quit her job for one app", "lines": [{"id": "S01"}]}
    sbp.write_text(json.dumps(sb))
    (yt.root.parent / "film" / "short_source.txt").write_text("cut\n")  # its own Short failed: the clip went in
    yt.run()
    yt.run(later=80)
    assert yt.uploads[1] == "He built it in a weekend #shorts"


def test_short_title_uses_its_own_script_and_survives_a_null_trailer(yt):
    sbp = yt.root / "episodes" / SLUG / "storyboard.json"
    sb = json.loads(sbp.read_text())
    sb.update(trailer=None, short={"hook": "She quit her job for one app", "lines": [{"id": "S01"}]})
    sbp.write_text(json.dumps(sb))
    (yt.root.parent / "film" / "short_source.txt").write_text("own\n")
    yt.run()
    yt.run(later=80)
    assert yt.uploads[1] == "She quit her job for one app #shorts"


def test_film_gap_counts_from_the_real_time_it_went_public():
    """A film public at 20:00 on the 20th: one approved at 01:00 on the 22nd (29 h later) waits for its slot."""
    import datetime as dt
    led = {"videos": [{"slug": "a", "kind": "long", "publish_at": "2026-12-20T20:00:00Z", "published": "2026-12-20"},
                      {"slug": "b", "kind": "long", "publish_at": "2026-12-19T10:00:00+00:00"}]}
    film_at, short_at = U.publish_plan(led, now=dt.datetime(2026, 12, 22, 1, 0), slug="c")
    assert film_at == "2026-12-23T14:00:00Z" and short_at == "2026-12-24T14:00:00Z"
    assert U.publish_plan(led, now=dt.datetime(2026, 12, 22, 21, 0), slug="c")[0] is None  # 49 h later: at once


def test_a_film_that_goes_public_at_once_records_the_time(yt):
    out = yt.run()
    led = json.load(open(yt.root / "data" / "videos.json"))
    film = next(v for v in led["videos"] if v["slug"] == SLUG)
    assert out["film_publish_at"] is None and film["publish_at"] == out["public_at"] and "T" in film["publish_at"]


def test_two_films_approved_together_are_kept_apart_even_if_the_ledger_lost_one(yt):
    """The other film's ledger entry was lost in a push clash: its upload.json still spaces this one."""
    other = yt.root / "episodes" / "other"
    other.mkdir()
    import datetime as dt
    now = dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    (other / "upload.json").write_text(json.dumps({"slug": "other", "film_id": "X", "public_at": now,
                                                   "film_publish_at": None, "uploaded": now[:10]}))
    out = yt.run()
    assert out["film_publish_at"] is not None  # (scheduled at least 2 days after the other film)
