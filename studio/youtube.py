"""YouTube directly, with the owner's own free API project; Zapier is only the spare route (owner, 25 Dec 2026: the
studio must not depend on Zapier or its 100 free tasks a month).

Why this is possible now: until 2 Nov 2026 YouTube locked every upload from an unaudited project as private; Google
ended that rule (developers.google.com/youtube/v3/revision_history, 2 Nov 2026). Uploads have their own free allowance
of 100 a day, everything else shares 10,000 units a day.

- api / get / set_thumb / find_upload / finish: direct first, Zapier when our own key is missing or refused.
- upload: direct once data/settings.json says "youtube_direct_upload": true (set after a real test upload), else
  Zapier. A file goes up private and becomes public or scheduled together with its labels.
- Every direct call first proves that the key belongs to CHANNEL: the owner has another channel too.
Command line: python studio/youtube.py check (read-only) | test (uploads a 5-second unlisted clip, checks, deletes it;
only when the owner has said yes).
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import zapier  # noqa: E402

V3 = "https://www.googleapis.com/youtube/v3"
UP = "https://www.googleapis.com/upload/youtube/v3"
CHANNEL = zapier.CHANNEL
CHUNK = 32 * 1024 * 1024
_KEY = {}


class Refused(RuntimeError):
    """Our own key can't do this (missing, cancelled, wrong channel, missing right): the spare route may."""


def _open(req, timeout=600):
    return urllib.request.urlopen(req, timeout=timeout)


def _count(url, method):
    try:
        from studio import budget
        budget.charge("yt", 1 if "/upload/youtube/v3/videos" in url else budget.yt_cost(url.split("?")[0], method),
                      os.environ.get("GITHUB_WORKFLOW") or "studio")
    except Exception:
        pass


def _call(tok, method, url, query=None, body=None, raw=None, headers=None):
    h = {"Authorization": f"Bearer {tok}", **(headers or {})}
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    if body is not None:
        h["Content-Type"] = "application/json"
    full = url + (("&" if "?" in url else "?") + urllib.parse.urlencode(query) if query else "")
    _count(url, method)
    try:
        with _open(urllib.request.Request(full, data=data, headers=h, method=method)) as r:
            text = r.read().decode("utf-8", "replace")
            return r.headers, (json.loads(text) if text.strip().startswith("{") else {})
    except urllib.error.HTTPError as e:
        if e.code == 308:
            raise
        why = e.read().decode("utf-8", "replace")[:400]
        if e.code == 401 or (e.code == 403 and ("insufficient" in why.lower() or "quota" in why.lower())):
            raise Refused(f"YouTube refused our own key: HTTP {e.code} {why}") from None
        raise RuntimeError(f"YouTube: HTTP {e.code} {why}") from None


def key():
    """A working access token of the Money & Machines channel, or None (then the spare route is used)."""
    if _KEY.get("until", 0) > time.time():
        return _KEY["tok"]
    from studio.analytics import token
    tok = None
    try:
        tok = token()
        if tok:
            _, ch = _call(tok, "GET", f"{V3}/channels", {"part": "snippet", "mine": "true"})
            names = [((c.get("snippet") or {}).get("title") or "") for c in ch.get("items") or []]
            if CHANNEL not in names:
                print(f"[youtube] our own key belongs to another channel, not {CHANNEL}: not used", flush=True)
                tok = None
    except Exception as e:
        print(f"[youtube] our own key can't be used now ({type(e).__name__}: {str(e)[:160]})", flush=True)
        tok = None
    _KEY.update(tok=tok, until=time.time() + (2700 if tok else 300))
    return tok


def available():
    return bool(os.environ.get("YT_REFRESH_TOKEN")) or zapier.available()


def _spare(what, why):
    if not zapier.available():
        raise RuntimeError(f"YouTube can't be reached: {why}, and there is no spare route")
    print(f"[youtube] {what}: through Zapier ({str(why)[:140]})", flush=True)


def api(method, url, query=None, body=None):
    """A change on YouTube (labels, privacy, titles, playlists)."""
    tok, why = key(), "our own key isn't usable"
    if tok:
        try:
            return _call(tok, method, url, query, body)[1]
        except Refused as e:
            why = e
    _spare(f"{method} {url.split('/')[-1]}", why)
    return zapier.youtube_api(method, url, query, body)


def get(url, query=None):
    tok, why = key(), "our own key isn't usable"
    if tok:
        try:
            return _call(tok, "GET", url, query)[1]
        except Refused as e:
            why = e
    _spare(f"read {url.split('/')[-1]}", why)
    return zapier.youtube_get(url, query)


def set_thumb(vid, src):
    """src: a file, or the public link of one."""
    tok, why = key(), "our own key isn't usable"
    if tok:
        raw = open(src, "rb").read() if os.path.exists(src) else _open(urllib.request.Request(src)).read()
        try:
            _call(tok, "POST", f"{UP}/thumbnails/set", {"videoId": vid}, raw=raw,
                  headers={"Content-Type": "image/png" if raw[:4] == b"\x89PNG" else "image/jpeg"})
            return
        except Refused as e:
            why = e
    _spare("thumbnail", why)
    zapier._write("upload_video_thumbnail", "youtube_update_video_thumbnail",
                  {"video_id": vid, "thumbnail": src if str(src).startswith("http") else zapier.public_url(src)})


def find_upload(title):
    """The id of a recent upload on the channel with exactly this title (also private / scheduled ones), or None.
    Used when an earlier upload try ended without an id, so a film is never put on YouTube twice."""
    ch = get(f"{V3}/channels", {"part": "contentDetails", "mine": "true"})
    up = (((ch.get("items") or [{}])[0].get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads")
    if not up:
        raise RuntimeError(f"couldn't read the channel's uploads list: {str(ch)[:200]}")
    r = get(f"{V3}/playlistItems", {"part": "snippet", "playlistId": up, "maxResults": "25"})
    want = title[:100].strip()
    for it in r.get("items") or []:
        sn = it.get("snippet") or {}
        if str(sn.get("title", "")).strip() == want:
            return (sn.get("resourceId") or {}).get("videoId")
    return None


def _status(privacy, publish_at):
    return dict({"privacyStatus": "private", "publishAt": publish_at} if publish_at else {"privacyStatus": privacy},
                selfDeclaredMadeForKids=False, containsSyntheticMedia=True, embeddable=True, license="youtube")


def _snippet(title, description, tags):
    return {"title": title[:100], "description": description[:4900], "tags": tags, "categoryId": "27",  # Education
            "defaultLanguage": "en", "defaultAudioLanguage": "en"}


def _label(vid, title, description, tags, privacy, publish_at=None):
    # category, language and YouTube's "altered or synthetic content" label together with the final privacy. The label
    # is sent once more on its own (part=status), which YouTube is known to accept. It can't be read back: YouTube
    # never returns containsSyntheticMedia on a read (19 Dec 2026).
    api("PUT", f"{V3}/videos", {"part": "snippet,status"},
        {"id": vid, "snippet": _snippet(title, description, tags), "status": _status(privacy, publish_at)})
    api("PUT", f"{V3}/videos", {"part": "status"}, {"id": vid, "status": _status(privacy, publish_at)})


def finish(vid, title, description, tags, privacy, publish_at=None, thumb=None):
    """Sets the thumbnail (direct route only: Zapier sends it with the file), the labels and the final privacy (3 tries). With publish_at (an ISO time) the video stays private
    and YouTube makes it public by itself at that time."""
    for attempt in range(3):
        try:
            if thumb and os.path.exists(thumb) and key():
                set_thumb(vid, thumb)
                thumb = None
            _label(vid, title, description, tags, privacy, publish_at)
            return
        except Exception:
            if attempt == 2:
                raise
            time.sleep(20 * (attempt + 1))


def visible_as(vid, privacy, publish_at=None):
    """YouTube really shows the video as asked (it could keep one private without an error)."""
    st = ((get(f"{V3}/videos", {"part": "status", "id": vid}).get("items") or [{}])[0]).get("status") or {}
    return bool(st.get("publishAt")) if publish_at else st.get("privacyStatus") == privacy


def direct_upload_on():
    try:
        s = json.load(open(os.path.join(ROOT, "data", "settings.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return bool(s.get("youtube_direct_upload"))


def _send(tok, session, path):
    """The file in pieces; after a broken connection YouTube is asked how much arrived and the rest is sent."""
    size, sent, fails = os.path.getsize(path), 0, 0
    with open(path, "rb") as f:
        while True:
            f.seek(sent)
            data = f.read(CHUNK) if sent < size else b""
            rng = f"bytes {sent}-{sent + len(data) - 1}/{size}" if data and not fails else f"bytes */{size}"
            body = data if data and not fails else b""
            try:
                with _open(urllib.request.Request(session, data=body, method="PUT", headers={
                        "Authorization": f"Bearer {tok}", "Content-Range": rng, "Content-Length": str(len(body))})) as r:
                    return json.loads(r.read())["id"]
            except urllib.error.HTTPError as e:
                if e.code == 308:  # so much has arrived; send the next piece
                    got = e.headers.get("Range")
                    sent, fails = (int(got.split("-")[1]) + 1 if got else 0), 0
                    print(f"[youtube] {os.path.basename(path)}: {sent * 100 // size}%", flush=True)
                    continue
                if e.code < 500:
                    raise RuntimeError(f"YouTube stopped the upload: HTTP {e.code} "
                                       f"{e.read().decode('utf-8', 'replace')[:300]}") from None
            except (urllib.error.URLError, OSError):
                pass
            fails += 1
            if fails > 6:
                raise RuntimeError("the upload to YouTube kept breaking off")
            time.sleep(min(60, 5 * 2 ** fails))


def upload(path, title, description, tags, privacy="private", thumb=None, video_tag=None, thumb_tag=None, on_id=None,
           publish_at=None):
    """Puts a file on YouTube and returns its id. Never two routes for one file: Zapier is used only when our own
    upload could not even be started."""
    tok, why = (key() if direct_upload_on() else None), "our own uploads aren't switched on or the key isn't usable"
    session = None
    if tok:
        try:
            hdr, _ = _call(tok, "POST", f"{UP}/videos", {
                "uploadType": "resumable", "part": "snippet,status,paidProductPlacementDetails",
                "notifySubscribers": "true" if privacy == "public" or publish_at else "false"},
                {"snippet": _snippet(title, description, tags), "status": _status("private", None),
                 "paidProductPlacementDetails": {"hasPaidProductPlacement": False}},
                headers={"X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(os.path.getsize(path))})
            session = hdr["Location"]
        except Refused as e:
            why = e
    if not session:
        _spare("upload", why)
        return zapier.upload(path, title, description, tags, privacy=privacy, thumb=thumb, video_tag=video_tag,
                             thumb_tag=thumb_tag, on_id=on_id, publish_at=publish_at)
    vid = _send(tok, session, path)
    if on_id:
        on_id(vid)  # saved at once: if a later step fails, a retry finishes this video instead of re-uploading
    finish(vid, title, description, tags, privacy, publish_at, thumb)
    if not visible_as(vid, privacy, publish_at):
        raise RuntimeError(f"YouTube kept {vid} private although it was asked for {publish_at or privacy}")
    return vid


def check():
    """Read-only: what our own key may do, and on which channel. Prints no key."""
    from studio.analytics import token
    tok = token()
    if not tok:
        print("own key: missing or refused")
        return
    info = json.loads(_open(urllib.request.Request(
        "https://oauth2.googleapis.com/tokeninfo?" + urllib.parse.urlencode({"access_token": tok}))).read())
    scopes = [s.split("/")[-1] for s in (info.get("scope") or "").split()]
    print("own key works; rights:", scopes)
    print("may upload and change videos:", "youtube" in scopes or "youtube.force-ssl" in scopes)
    print(f"belongs to {CHANNEL}:", bool(key()))
    if key():
        ch = _call(key(), "GET", f"{V3}/channels", {"part": "contentDetails,status", "mine": "true"})[1]["items"][0]
        print("long uploads:", (ch.get("status") or {}).get("longUploadsStatus"))
        r = get(f"{V3}/playlistItems", {"part": "status", "maxResults": "10",
                                        "playlistId": ch["contentDetails"]["relatedPlaylists"]["uploads"]})
        print("videos readable:", len(r.get("items") or []))
    print("direct uploads switched on:", direct_upload_on())


def test(path):
    """ONLY after the owner's yes: a short unlisted clip goes up, is read back twice and deleted again."""
    tok = key()
    if not tok:
        raise SystemExit("own key isn't usable: nothing uploaded")
    hdr, _ = _call(tok, "POST", f"{UP}/videos", {"uploadType": "resumable", "part": "snippet,status", "notifySubscribers": "false"},
                   {"snippet": _snippet("Studio connection test", "Automatic test, deleted right away.", ["test"]),
                    "status": _status("unlisted", None)},
                   headers={"X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(os.path.getsize(path))})
    vid = _send(tok, hdr["Location"], path)
    try:
        ok = False
        for _ in range(20):  # (a lock would show once YouTube has processed the clip)
            time.sleep(30)
            v = (get(f"{V3}/videos", {"part": "status,processingDetails", "id": vid}).get("items") or [{}])[0]
            s, p = v.get("status") or {}, (v.get("processingDetails") or {}).get("processingStatus")
            print("status:", s.get("privacyStatus"), s.get("uploadStatus"), p, flush=True)
            if p == "succeeded" or s.get("uploadStatus") == "processed":
                ok = s.get("privacyStatus") == "unlisted"
                break
        print("RESULT: direct uploads", "WORK (the clip stayed unlisted)" if ok else "are NOT proven")
    finally:
        _call(tok, "DELETE", f"{V3}/videos", {"id": vid})
        print("test clip deleted")


if __name__ == "__main__":
    if sys.argv[1:2] == ["test"]:
        test(sys.argv[2])
    else:
        check()
