"""Our own YouTube connection: a film and everything around it goes out with no Zapier at all, never twice, never to
the owner's other channel; Zapier only steps in when our own key can't be used."""
import io
import json
import os
import urllib.error

import pytest

from studio import abtest, analytics, budget, playlists, takedown, upload as U, variety, youtube as Y, zapier

SLUG = "film"


class Google:
    """A small stand-in for YouTube's servers."""
    def __init__(self):
        self.videos, self.thumbs, self.calls = {}, [], []
        self.channel, self.refuse, self.breaks, self.locked, self.lost = "Money & Machines", None, 0, False, False
        self.got = b""

    def __call__(self, req, timeout=0):
        url, m = req.full_url, req.get_method()
        self.calls.append((m, url.split("?")[0].split("googleapis.com")[-1]))
        if self.refuse and m != "GET":
            raise urllib.error.HTTPError(url, 403, "x", {}, io.BytesIO(self.refuse))
        if url == "https://session":
            rng = req.headers["Content-range"]
            if self.breaks and req.data:
                self.breaks -= 1
                self.got += req.data[:3]  # (a part arrived before the line broke)
                raise urllib.error.URLError("reset")
            if rng.startswith("bytes */"):
                raise urllib.error.HTTPError(url, 308, "x", {"Range": f"bytes=0-{len(self.got) - 1}"} if self.got else {}, io.BytesIO())
            assert int(rng.split()[1].split("-")[0]) == len(self.got)
            self.got += req.data
            if len(self.got) < int(rng.split("/")[1]):
                raise urllib.error.HTTPError(url, 308, "x", {"Range": f"bytes=0-{len(self.got) - 1}"}, io.BytesIO())
            vid = f"v{len(self.videos) + 1}"
            self.videos[vid] = dict(self.meta, file=self.got)
            self.got = b""
            if self.lost:
                raise urllib.error.HTTPError(url, 410, "x", {}, io.BytesIO(b"gone"))
            return self.reply({"id": vid})
        if "uploadType=resumable" in url:
            self.meta = json.loads(req.data)
            assert self.meta["status"]["privacyStatus"] == "private"  # never public before its labels
            return self.reply({}, {"Location": "https://session"})
        if "/thumbnails/set" in url:
            self.thumbs.append(url.split("videoId=")[1])
            return self.reply({})
        if "/channels" in url:
            return self.reply({"items": [{"snippet": {"title": self.channel},
                                          "contentDetails": {"relatedPlaylists": {"uploads": "UU"}}}]})
        if "/playlistItems" in url and m == "GET":
            return self.reply({"items": [{"snippet": {"title": v["snippet"]["title"], "resourceId": {"videoId": k}}}
                                         for k, v in self.videos.items()]})
        if "/videos" in url and m == "PUT":
            b = json.loads(req.data)
            self.videos[b["id"]].update({k: x for k, x in b.items() if k in ("snippet", "status")})
            return self.reply(b)
        if "/videos" in url:
            v = self.videos[url.split("id=")[1].split("&")[0]]
            st = {"privacyStatus": "private"} if self.locked else v["status"]
            return self.reply({"items": [{"status": st, "snippet": v["snippet"]}]})
        return self.reply({"id": "PL1"})

    @staticmethod
    def reply(d, headers=None):
        class R(io.BytesIO):
            pass
        r = R(json.dumps(d).encode())
        r.headers = headers or {}
        return r


@pytest.fixture
def g(tmp_path, monkeypatch):
    for k in ("ZAPIER_MCP_URL", "ZAPIER_MCP_TOKEN"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("YT_REFRESH_TOKEN", "r")
    root = tmp_path / "repo"
    (root / "data").mkdir(parents=True)
    (root / "episodes" / SLUG).mkdir(parents=True)
    (root / "data" / "settings.json").write_text('{"youtube_direct_upload": true}')
    (root / "data" / "videos.json").write_text(json.dumps({"videos": [{"slug": SLUG, "kind": "long"}]}))
    (root / "episodes" / SLUG / "storyboard.json").write_text(json.dumps({"title": "T", "film": "f", "subject": "A / B"}))
    d = tmp_path / "film"
    d.mkdir()
    (d / "description.txt").write_text("TITLE\nThe Film\n\nDESCRIPTION\nTrue.\n")
    (d / "f.mp4").write_bytes(b"0123456789")
    (d / "f_trailer_short.mp4").write_bytes(b"short")
    (d / "thumbnail.png").write_bytes(b"\x89PNG....")
    google = Google()
    monkeypatch.setattr(U, "ROOT", str(root))
    monkeypatch.setattr(Y, "ROOT", str(root))
    monkeypatch.setattr(variety, "LEDGER", str(root / "data" / "videos.json"))
    monkeypatch.setattr(playlists, "FILE", str(root / "data" / "playlists.json"))
    monkeypatch.setattr(playlists, "theme_for", lambda *a: None)
    monkeypatch.setattr(budget, "FILE", str(tmp_path / "usage.json"))
    monkeypatch.setattr(U, "SHORT_UPLOAD_GAP_MIN", 0)
    monkeypatch.setattr(U, "ATTEMPT_WAIT_MIN", 0)
    monkeypatch.setattr(analytics, "token", lambda: "tok")
    monkeypatch.setattr(Y, "_open", google)
    monkeypatch.setattr(Y, "CHUNK", 4)
    monkeypatch.setattr(Y.time, "sleep", lambda s: None)
    monkeypatch.setattr(Y, "_KEY", {})
    google.run = lambda: U.main(SLUG, str(d))
    return google


def spare(monkeypatch):
    used = []
    monkeypatch.setenv("ZAPIER_MCP_URL", "https://zapier.invalid/mcp")
    monkeypatch.setattr(zapier, "upload", lambda *a, **k: used.append("upload") or "z1")
    monkeypatch.setattr(zapier, "youtube_api", lambda *a, **k: used.append("api") or {})
    monkeypatch.setattr(zapier, "youtube_get", lambda *a, **k: used.append("get") or {})
    return used


def test_a_film_and_its_short_go_out_with_no_zapier_at_all(g):
    out = g.run()
    film, short = g.videos[out["film_id"]], g.videos[out["short_id"]]
    assert film["file"] == b"0123456789" and short["file"] == b"short"
    assert film["status"]["privacyStatus"] == "public" and film["status"]["containsSyntheticMedia"] is True
    assert short["status"]["privacyStatus"] == "private" and short["status"]["publishAt"]
    assert g.thumbs == [out["film_id"]] and budget.used("zapier") == 0
    assert film["paidProductPlacementDetails"] == {"hasPaidProductPlacement": False}
    assert g.run()["film_id"] == out["film_id"] and len(g.videos) == 2  # run again: nothing twice


def test_a_broken_line_is_picked_up_where_it_stopped(g):
    g.breaks = 2
    assert g.videos[g.run()["film_id"]]["file"] == b"0123456789"


def test_a_lost_answer_never_puts_the_film_up_twice(g, monkeypatch):
    used = spare(monkeypatch)
    g.lost = True
    with pytest.raises(RuntimeError, match="410"):
        g.run()
    assert not used  # (the file may have arrived: the spare route must not send it again)
    g.lost = False
    out = g.run()
    assert out["film_id"] == "v1" and [v["snippet"]["title"] for v in g.videos.values()].count("The Film") == 1
    assert g.thumbs == ["v1"]


def test_zapier_steps_in_only_when_our_key_is_refused(g, monkeypatch):
    used = spare(monkeypatch)
    g.refuse = b'{"error": {"message": "Request had insufficient authentication scopes."}}'
    assert Y.upload(__file__, "T", "D", []) == "z1" and used == ["upload"]
    g.refuse = b'{"error": {"message": "invalid title"}}'
    with pytest.raises(RuntimeError, match="invalid title"):  # (our mistake: Zapier would not fix it)
        Y.api("PUT", f"{Y.V3}/videos", {"part": "status"}, {"id": "v1"})
    assert used == ["upload"]


def test_a_key_of_another_channel_is_never_used(g, monkeypatch):
    g.channel = "Corporate Mind Games"
    with pytest.raises(RuntimeError, match="no spare route"):
        g.run()
    assert not g.videos
    used = spare(monkeypatch)
    monkeypatch.setattr(Y, "_KEY", {})
    Y.upload(__file__, "T", "D", [])
    assert used == ["upload"] and not g.videos


def test_until_the_switch_is_on_films_take_the_spare_route_but_the_rest_is_direct(g, monkeypatch):
    used = spare(monkeypatch)
    with open(os.path.join(Y.ROOT, "data", "settings.json"), "w") as f:
        f.write("{}")
    assert Y.upload(__file__, "T", "D", []) == "z1"
    Y.api("POST", f"{Y.V3}/playlists", {"part": "snippet"}, {})
    assert used == ["upload"]


def test_a_video_youtube_keeps_private_is_noticed(g):
    g.locked = True
    with pytest.raises(RuntimeError, match="kept v1 private"):
        g.run()


def test_tests_playlists_and_takedowns_cost_no_zapier_tasks(g, monkeypatch):
    used = spare(monkeypatch)
    out = g.run()
    v = {"youtube_id": out["film_id"], "slug": SLUG, "title": "The Film"}
    abtest.set_title(v, "Another title")
    assert g.videos["v1"]["snippet"]["title"] == "Another title"
    takedown.make_private(Y.api, out["film_id"])
    assert g.videos["v1"]["status"]["privacyStatus"] == "private"
    assert out["playlists"] and not used and budget.used("zapier") == 0
