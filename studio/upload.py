"""Stage 8: upload a finished film and its trailer Short to YouTube as PRIVATE videos.

python studio/upload.py <slug> <film_dir>       (film_dir holds <film>.mp4, <film>_trailer_short.mp4, description.txt)

- Title and description come from description.txt (sections TITLE, DESCRIPTION, CHAPTERS, TOOLS..., SOURCES,
  MADE WITH; the UPLOAD SETTINGS section is for people and is not uploaded).
- Every upload is marked as altered/synthetic content (containsSyntheticMedia) and not made for kids.
- A thumbnail is made from the film (studio/thumbnail.py) and set if the channel allows custom thumbnails.
- Results go into data/videos.json (youtube_id) so the weekly learning job can read their analytics.
Needs GitHub Secrets YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN.
"""
import datetime
import json
import shutil
import os
import re
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import variety  # noqa: E402
from studio.analytics import token  # noqa: E402

API = "https://www.googleapis.com"


def sections(text):
    out, cur = {}, None
    for ln in text.split("\n"):
        if re.fullmatch(r"[A-Z][A-Z ,/&]+", ln.strip()) and len(ln.strip()) > 3:
            cur = ln.strip()
            out[cur] = []
        elif cur:
            out[cur].append(ln)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def description_for(desc_path, short=False):
    s = sections(open(desc_path, encoding="utf-8").read())
    title = s.get("TITLE", "").split("\n")[0][:100]
    body = [s.get("DESCRIPTION", "")]
    if not short:
        for k in s:
            if k not in ("TITLE", "DESCRIPTION") and not k.startswith("UPLOAD") and not k.startswith("YOUTUBE STUDIO"):
                body.append(f"{k.title()}\n{s[k]}")
    return title, "\n\n".join(b for b in body if b)[:4900]


def call(method, url, tok, body=None, headers=None, raw=None):
    h = {"Authorization": f"Bearer {tok}", **(headers or {})}
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    if body is not None:
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    try:  # (counted in data/usage.json; an upload is urgent, so it is never refused for the budget)
        from studio import budget
        if "googleapis.com/upload/youtube" in url or "/youtube/v3/" in url:
            budget.charge("yt", budget.YT_COST["videos.insert"] if "/upload/youtube/v3/videos" in url and
                          method == "POST" and "uploadType" in url else budget.yt_cost(url.split("?")[0], method),
                          "upload")
    except Exception:
        pass
    with urllib.request.urlopen(req, timeout=600) as r:
        return r.headers, r.read()


def api_upload_allowed():
    """YouTube locks every video uploaded through an API project that has not passed YouTube's compliance audit as
    private, for good, with no appeal (developers.google.com/youtube/v3/docs/videos/insert). So nothing is uploaded
    until the owner's project has passed the audit: data/settings.json "youtube_audit_passed": true."""
    p = os.path.join(ROOT, "data", "settings.json")
    return bool(json.load(open(p)).get("youtube_audit_passed")) if os.path.exists(p) else False


def upload_video(tok, path, title, description, tags, short=False, privacy="public", thumb=None, video_tag=None,
                 thumb_tag=None, on_id=None, publish_at=None):
    """privacy: what the video should end as. The owner already watched and approved it, so by default it goes
    public (owner, 14 Dec 2026: approve = it goes ahead)."""
    if not api_upload_allowed():
        from studio import zapier
        if zapier.available():  # owner's choice while the audit is pending (studio/zapier.py)
            return zapier.upload(path, title, description, tags, privacy=privacy, thumb=thumb, video_tag=video_tag,
                                 thumb_tag=thumb_tag, on_id=on_id, publish_at=publish_at)
        raise SystemExit("Not uploading: the YouTube API project has not passed YouTube's audit yet, and YouTube "
                         "would lock this video as private for good. See docs/YOUTUBE_SETUP.md.")
    meta = {"snippet": {"title": title, "description": description, "tags": tags, "categoryId": "27",
                        "defaultLanguage": "en", "defaultAudioLanguage": "en"},
            "status": dict({"privacyStatus": "private", "publishAt": publish_at} if publish_at else
                           {"privacyStatus": privacy}, selfDeclaredMadeForKids=False, containsSyntheticMedia=True,
                           embeddable=True)}
    size = os.path.getsize(path)
    hdr, _ = call("POST", f"{API}/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status", tok, meta,
                  {"X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)})
    loc = hdr["Location"]
    chunk, sent = 32 * 1024 * 1024, 0
    with open(path, "rb") as f:
        while sent < size:
            data = f.read(chunk)
            end = sent + len(data) - 1
            try:
                _, body = call("PUT", loc, tok, raw=data, headers={"Content-Length": str(len(data)),
                                                                   "Content-Range": f"bytes {sent}-{end}/{size}"})
                return json.loads(body)["id"]
            except urllib.error.HTTPError as e:
                if e.code != 308:  # 308 = chunk received, send the next one
                    raise
            sent = end + 1
            print(f"[upload] {os.path.basename(path)}: {sent * 100 // size}%", flush=True)
    raise RuntimeError("upload ended without a video id")


def set_thumbnail(tok, vid, png):
    try:
        call("POST", f"{API}/upload/youtube/v3/thumbnails/set?videoId={vid}", tok, raw=open(png, "rb").read(),
             headers={"Content-Type": "image/jpeg" if png.endswith(".jpg") else "image/png"})
        return True
    except urllib.error.HTTPError as e:
        print(f"[upload] thumbnail not set (HTTP {e.code}: the channel may need phone verification)", flush=True)
        return False


FILM_GAP_DAYS = 2      # (owner, 20 Dec 2026: "if it's made, why wait" - a film goes public as soon as it is approved;
                       # only if two are approved within 2 days does the second wait, so a film and the other's Short
                       # never go up on the same day)
PUBLISH_HOUR_UTC = 14  # 7:30 pm in India, 9 am in New York: an hour that suits the channel's main audiences
ATTEMPT_WAIT_MIN = 30  # an upload try that ended without an id is looked for on the channel only after this long
SHORT_DELAY_H = 24     # the trailer Short goes up a day after its film, never at the same time
SHORT_UPLOAD_GAP_MIN = 75  # (owner, 25 Dec 2026: the two files must not even REACH YouTube together - at least an hour
                           # between the uploads; the Short is then scheduled to go public a day after the film)


def _utc():
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None, microsecond=0)


def short_wait(out, now=None):
    """Minutes until the Short may be uploaded (0 = now). A film uploaded before this rule has no time: no wait."""
    at = out.get("film_uploaded_at")
    if not at:
        return 0
    due = datetime.datetime.fromisoformat(at.replace("Z", "")) + datetime.timedelta(minutes=SHORT_UPLOAD_GAP_MIN)
    return max(0, int(-(-(due - (now or _utc())).total_seconds() // 60)))


def publish_plan(led, now=None, slug=None):
    """When the film and its trailer Short go public (owner, 18 Dec 2026: posting two videos at once is a problem).
    Films are at least FILM_GAP_DAYS apart even if several are approved together; each goes up at PUBLISH_HOUR_UTC.
    Returns (film_at, short_at) as ISO times; film_at is None when it can go public right away."""
    now = now or datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    last = None
    for v in led.get("videos", []):
        if v.get("kind") == "short" or v.get("slug") == slug or not (v.get("publish_at") or v.get("published")):
            continue
        try:
            t = datetime.datetime.fromisoformat(str(v.get("publish_at") or v["published"]).replace("Z", ""))
        except ValueError:
            continue
        if t.tzinfo:  # ("...+00:00": compared with the naive UTC clock, it would crash the upload)
            t = t.astimezone(datetime.timezone.utc).replace(tzinfo=None)
        last = t if last is None or t > last else last
    slot = now if last is None else max(now, last + datetime.timedelta(days=FILM_GAP_DAYS))
    if slot - now < datetime.timedelta(hours=2):  # the slot is now: publish at once (no waiting for the hour)
        film_at, film_t = None, now
    else:
        film_t = slot.replace(hour=PUBLISH_HOUR_UTC, minute=0, second=0, microsecond=0)
        if film_t < slot:
            film_t += datetime.timedelta(days=1)
        film_at = film_t.strftime("%Y-%m-%dT%H:%M:%SZ")
    short_at = (film_t + datetime.timedelta(hours=SHORT_DELAY_H)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return film_at, short_at


def uploaded_films(exclude=None):
    """Every film already on YouTube, from its own episodes/<slug>/upload.json (written the moment YouTube returns an
    id). The ledger can lose a film's entry when two pushes clash; these files can't, so two films approved together
    are still kept apart."""
    import glob
    out = []
    for p in glob.glob(os.path.join(ROOT, "episodes", "*", "upload.json")):
        try:
            u = json.load(open(p))
        except (OSError, ValueError):
            continue
        if not isinstance(u, dict) or not u.get("film_id") or u.get("slug") == exclude:
            continue
        when = u.get("film_publish_at") or u.get("public_at") or u.get("uploaded")
        if when:
            out.append({"slug": u.get("slug") or os.path.basename(os.path.dirname(p)), "kind": "long",
                        "publish_at": when})
    return out


def short_hook(sb, film_dir, fallback=None):
    """The Short's hook for its title: from its own script (sb["short"]), or from the trailer cut from the film when
    that is what was made (film release short_source.txt, written by studio/trailer.py build_all)."""
    try:
        src = open(os.path.join(film_dir, "short_source.txt")).read().strip()
    except OSError:
        src = ""
    own = (sb.get("short") or {}).get("hook") if isinstance(sb.get("short"), dict) else None
    cut = (sb.get("trailer") or {}).get("hook") if isinstance(sb.get("trailer"), dict) else None
    for h in ((cut, own) if src == "cut" else (own, cut)) + (fallback,):
        if isinstance(h, str) and h.strip():
            return h.strip()
    return ""


def short_text(sb, hook, film_id):
    title = (hook[:85] + " #shorts") if hook else f"{str(sb.get('title') or '')[:85]} #shorts"
    body = (f"{hook}\nWatch the full story: https://youtu.be/{film_id}\n\n{sb.get('disclaimer', '')}\n\n"
            "#shorts #ai #startup")
    return title, body


def main(slug, film_dir):
    led = json.load(open(os.path.join(ROOT, "data", "videos.json"), encoding="utf-8"))
    held = next((v.get("hold") for v in led["videos"] if v["slug"] == slug), None)
    if held:
        raise SystemExit(f"{slug} is on hold and won't be uploaded: {held}")
    from studio import zapier
    tok = token() if api_upload_allowed() else None
    if not tok and not zapier.available():
        raise SystemExit("YouTube is not connected yet (Zapier: secret ZAPIER_MCP_URL; or our own API project "
                         "after YouTube's audit: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN)")
    sb = json.load(open(os.path.join(ROOT, "episodes", slug, "storyboard.json"), encoding="utf-8"))
    desc = os.path.join(film_dir, "description.txt")
    if os.path.exists(os.path.join(ROOT, "episodes", slug, "description.md")) and \
            os.path.exists(os.path.join(film_dir, "timeline.json")):  # (the owner may have asked for a new title or
        from studio import describe                                    #  description after the cut: /change)
        describe.build(slug, os.path.join(film_dir, "timeline.json"), desc)
    st_src = os.path.join(film_dir, "short_timeline.json")
    if os.path.exists(st_src):  # (the Short's own script with timings, for the Shorts learner)
        os.makedirs(os.path.join(ROOT, "data", "timelines"), exist_ok=True)
        shutil.copy(st_src, os.path.join(ROOT, "data", "timelines", f"{slug}-trailer.json"))
    tl_src = os.path.join(film_dir, "timeline.json")
    if os.path.exists(tl_src):  # kept so the retention learner can see what was on screen when viewers left
        os.makedirs(os.path.join(ROOT, "data", "timelines"), exist_ok=True)
        shutil.copy(tl_src, os.path.join(ROOT, "data", "timelines", f"{slug}.json"))
    title, body = description_for(desc)
    tags = ["AI", "startup", "solo founder", "indie hacker", "business story", sb.get("subject", "").split("/")[0].strip()]
    film = os.path.join(film_dir, f"{sb['film']}.mp4")
    done_path = os.path.join(ROOT, "episodes", slug, "upload.json")
    # a retry must never upload the same film twice: ids are saved the moment YouTube returns them
    out = json.load(open(done_path)) if os.path.exists(done_path) else {}
    out.update(slug=slug, uploaded=out.get("uploaded") or datetime.date.today().isoformat())
    if "film_publish_at" not in out:  # decided once: a retry keeps the same schedule
        out["film_publish_at"], out["short_publish_at"] = publish_plan(
            {"videos": led["videos"] + uploaded_films(exclude=slug)}, slug=slug)
        if not out["film_publish_at"]:  # public right away: when exactly (the next film is spaced from it)
            out["public_at"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    def save():
        json.dump(out, open(done_path, "w"), indent=1)
    pick = sb.get("thumbnail_pick")  # owner's choice (/thumb N); otherwise the one the AI chose
    thumb = os.path.join(film_dir, f"thumbnail_{pick}.png" if pick else "thumbnail.png")
    if not os.path.exists(thumb):
        thumb = os.path.join(film_dir, "thumbnail.png")
    if os.path.exists(thumb[:-4] + ".jpg"):
        thumb = thumb[:-4] + ".jpg"  # same picture, small enough for YouTube's 2 MB limit
    tag, ttag = os.environ.get("TAG"), os.environ.get("TTAG")
    def got(key):
        def f(vid):
            out[key], out[key + "_labels_pending"] = vid, True
            out[key.replace("_id", "_uploaded_at")] = _utc().isoformat() + "Z"
            save()
        return f

    def finish_pending(key, t, b, tg):
        if out.get(key + "_labels_pending"):  # uploaded earlier, but its labels/privacy weren't set yet
            zapier.finish(out[key], t, b, tg, "public",
                          out.get("film_publish_at") if key == "film_id" else out.get("short_publish_at"))
            out.pop(key + "_labels_pending")
            save()

    def earlier_try(key, t):
        """An earlier run started this upload but never got its id back (e.g. Zapier timed out while YouTube went on
        with it): look for it on the channel instead of uploading it a second time."""
        if out.get(key) or not out.get(key + "_attempt") or tok:
            return
        at = datetime.datetime.strptime(out[key + "_attempt"], "%Y-%m-%dT%H:%M:%SZ")
        if datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) - at < datetime.timedelta(minutes=ATTEMPT_WAIT_MIN):
            raise RuntimeError("an earlier upload try may still be finishing on YouTube: checking again later")
        vid = zapier.find_upload(t)  # (if this can't be read, the run fails and is retried: never a blind re-upload)
        if vid:
            print(f"[upload] the earlier try did reach YouTube ({vid}): finishing it, not uploading again", flush=True)
            out[key], out[key + "_labels_pending"] = vid, True
            out.setdefault(key.replace("_id", "_uploaded_at"), _utc().isoformat() + "Z")
            save()

    def trying(key):
        out[key + "_attempt"] = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%dT%H:%M:%SZ")
        save()

    ftags = [t for t in tags if t]
    earlier_try("film_id", title or sb["title"])
    if not out.get("film_id"):
        trying("film_id")
        out["film_id"] = upload_video(tok, film, title or sb["title"], body, ftags, thumb=thumb, video_tag=tag,
                                      thumb_tag=ttag or tag, on_id=got("film_id"),
                                      publish_at=out.get("film_publish_at"))
        out.pop("film_id_labels_pending", None)
        out.setdefault("film_uploaded_at", _utc().isoformat() + "Z")
        save()
    finish_pending("film_id", title or sb["title"], body, ftags)
    print(f"[upload] film: https://youtu.be/{out['film_id']}", flush=True)
    if len(out.get("playlists") or []) < 2:  # (owner, 20 Dec 2026: themed playlists keep viewers watching one after
        # another; "All stories" + its theme - a retry adds the theme if the free AI was out the first time)
        from studio import playlists
        out["playlists"] = playlists.add(out["film_id"], sb)
        save()
    if tok and os.path.exists(thumb):  # (through Zapier the thumbnail goes with the upload)
        out["thumbnail"] = set_thumbnail(tok, out["film_id"], thumb)
    trailer = os.path.join(film_dir, f"{sb['film']}_trailer_short.mp4")
    t_title, t_body = short_text(sb, short_hook(sb, film_dir, title), out["film_id"])
    wait = short_wait(out) if os.path.exists(trailer) and not out.get("short_id") else 0
    if wait:  # this run was the film's; the conductor starts the Short's own run once the hour has passed
        due = _utc() + datetime.timedelta(minutes=wait)
        out["short_upload_after"] = due.isoformat() + "Z"
        print(f"[upload] the Short is uploaded separately, not before {out['short_upload_after']}", flush=True)
    else:
        out.pop("short_upload_after", None)
        if out.get("short_publish_at") and not out.get("short_id"):  # (a late retry: never a time already past)
            soon = (_utc() + datetime.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
            out["short_publish_at"] = max(out["short_publish_at"], soon)
    if os.path.exists(trailer) and not wait:
        earlier_try("short_id", t_title)
    if os.path.exists(trailer) and not wait and not out.get("short_id"):
        trying("short_id")
        out["short_id"] = upload_video(tok, trailer, t_title, t_body, tags[:5], short=True, video_tag=tag,
                                       on_id=got("short_id"), publish_at=out.get("short_publish_at"))
        out.pop("short_id_labels_pending", None)
        save()
    if out.get("short_id_labels_pending"):
        finish_pending("short_id", t_title, t_body, tags[:5])
        print(f"[upload] trailer Short: https://youtu.be/{out['short_id']}", flush=True)
    led = variety.load_ledger()
    for v in led["videos"]:
        if v["slug"] == slug:
            v["youtube_id"], v["published"] = out["film_id"], out["uploaded"]
            # (spaces the next film's slot: the real time, not just the day - a film that went public late in the
            # evening would otherwise let the next one out barely a day later)
            v["publish_at"] = out.get("film_publish_at") or out.get("public_at") or out["uploaded"]
    if out.get("short_id") and slug + "-trailer" not in {v["slug"] for v in led["videos"]}:
        led["videos"].append({"slug": slug + "-trailer", "kind": "short", "film": slug, "title": t_title,
                              "made": out["uploaded"], "youtube_id": out["short_id"], "published": out["uploaded"],
                              "publish_at": out.get("short_publish_at"), "recipe": sb.get("recipe", {}),
                              "results": {}})
    variety.save_ledger(led)
    save()
    return out


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1], sys.argv[2]), indent=1))
