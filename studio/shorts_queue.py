"""The Shorts calendar: every finished Short waits in a queue and goes out on its day, spread across the week.

python studio/shorts_queue.py status              -> what is queued, and whether a Short is due today
python studio/shorts_queue.py next                -> prints the next due item as JSON (or nothing)
python studio/shorts_queue.py upload <id> <file>  -> uploads it (private until Google's audit) and records it

Queue: data/shorts_queue.json. Items come from:
  - older (non-drawn) films' extra cut-down Short (storyboard "shorts", built as <film>_short_N.mp4 in the film
    release), added when the film is uploaded. Drawn films have none: their one Short has its own script and goes
    up with the film (owner, 19 Dec 2026);
  - AI-tool Shorts (studio/tool_shorts.py), added when they are approved.
Per week: data/settings.json "shorts_per_week" (set to 3; owner decision D2 allows 3-5), on fixed spread-out days.
Never two cut-downs of the same film in a row when something else is waiting, so the feed doesn't feel repetitive.
"""
import datetime
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
Q = os.path.join(ROOT, "data", "shorts_queue.json")
DAYS = {3: [0, 2, 4], 4: [0, 2, 4, 6], 5: [0, 1, 3, 4, 6]}  # Monday = 0


def load():
    return json.load(open(Q, encoding="utf-8")) if os.path.exists(Q) else {"items": []}


def save(q):
    json.dump(q, open(Q, "w", encoding="utf-8"), indent=1, ensure_ascii=False)


def per_week():
    p = os.path.join(ROOT, "data", "settings.json")
    n = json.load(open(p)).get("shorts_per_week", 4) if os.path.exists(p) else 4
    return min(5, max(3, int(n)))


def enqueue_film(slug, film_tag):
    """Add a film's extra Shorts (not the trailer, which is uploaded with the film)."""
    sb = json.load(open(os.path.join(ROOT, "episodes", slug, "storyboard.json"), encoding="utf-8"))
    q = load()
    if sb.get("style") == "cartoon":  # (owner, 19 Dec 2026: clips cut from a drawn film are off - its one Short
        return q                      #  has its own script and goes up with the film)
    have = {i["id"] for i in q["items"]}
    for n, spec in enumerate(sb.get("shorts") or [], 1):
        if not isinstance(spec, dict) or not (spec.get("title") or spec.get("hook")):
            continue
        iid = f"{slug}-short-{n}"
        if iid not in have:
            q["items"].append({"id": iid, "kind": "cutdown", "film": slug, "tag": film_tag,
                               "asset": f"{sb['film']}_short_{n}.mp4", "title": spec.get("title") or spec["hook"],
                               "hook": spec.get("hook", ""), "status": "queued",
                               "added": datetime.date.today().isoformat()})
    save(q)
    return q


def uploaded_on(day):
    from studio import variety
    return [v for v in variety.load_ledger()["videos"] if v.get("kind") == "short" and v.get("published") == day]


def next_due(today=None):
    today = today or datetime.date.today()
    if today.weekday() not in DAYS[per_week()] or uploaded_on(today.isoformat()):
        return None
    waiting = [i for i in load()["items"] if i["status"] in ("queued", "uploading")]  # (uploading: finish it)
    if not waiting:
        return None
    from studio import variety
    last = next((v for v in reversed(variety.load_ledger()["videos"]) if v.get("kind") == "short"), {})
    last_film = last.get("film") or last.get("slug", "").rsplit("-", 1)[0]
    other = [i for i in waiting if i.get("film") != last_film]  # mix sources when we can
    return (other or waiting)[0]


def upload(iid, path):
    from studio import upload as U, variety
    q = load()
    item = next(i for i in q["items"] if i["id"] == iid)
    from studio import zapier
    tok = U.token() if U.api_upload_allowed() else None
    if not tok and not zapier.available():
        raise SystemExit("YouTube is not connected yet")
    led = variety.load_ledger()
    film = next((v for v in led["videos"] if v["slug"] == item.get("film")), {})
    link = f"\nWatch the full story: https://youtu.be/{film['youtube_id']}\n" if film.get("youtube_id") else ""
    sb_p = os.path.join(ROOT, "episodes", item.get("film") or "-", "storyboard.json")
    disc = json.load(open(sb_p, encoding="utf-8")).get("disclaimer", "") if os.path.exists(sb_p) else \
        item.get("disclaimer", "")
    title = item["title"][:85] + " #shorts"
    body = f"{item.get('hook', '')}{link}\n{disc}\n\n#shorts #ai #startup"
    if not item.get("youtube_id") and item.get("attempt") and not tok:  # an earlier try ended without an id:
        found = zapier.find_upload(title)                                # look on the channel first (never twice)
        if found:
            item.update(status="uploading", youtube_id=found)
            save(q)
    if item.get("youtube_id"):  # already went up on an earlier try: never post it twice, just finish it
        from studio import zapier
        zapier.finish(item["youtube_id"], title, body, ["AI", "startup", "Shorts"], "public")
        item.update(status="uploaded", uploaded=item.get("uploaded") or datetime.date.today().isoformat())
        save(q)
        if iid not in {v["slug"] for v in led["videos"]}:
            led["videos"].append({"slug": iid, "kind": "short", "short_kind": item["kind"], "film": item.get("film"),
                                  "title": title, "made": item["uploaded"], "youtube_id": item["youtube_id"],
                                  "published": item["uploaded"], "recipe": item.get("recipe", {}), "results": {}})
            variety.save_ledger(led)
        return item["youtube_id"]

    def got(v):
        item.update(status="uploading", youtube_id=v)
        save(q)
    item["attempt"] = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%dT%H:%M:%SZ")
    save(q)

    vid = U.upload_video(tok, path, title, body, ["AI", "startup", "Shorts"], short=True, video_tag=item.get("tag"),
                         on_id=got)
    today = datetime.date.today().isoformat()
    item.update(status="uploaded", youtube_id=vid, uploaded=today)
    save(q)
    led["videos"].append({"slug": iid, "kind": "short", "short_kind": item["kind"], "film": item.get("film"),
                          "title": title, "made": today, "youtube_id": vid, "published": today,
                          "recipe": item.get("recipe", {}), "results": {}})
    variety.save_ledger(led)
    print(f"[shorts] uploaded {iid}: https://youtu.be/{vid}", flush=True)
    return vid


if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else "status"
    if a == "next":
        n = next_due()
        print(json.dumps(n) if n else "")
    elif a == "upload":
        try:
            upload(sys.argv[2], sys.argv[3])
        except BaseException as e:  # count it: after 3 failed days the Short is taken off the calendar
            q = load()
            it = next((i for i in q["items"] if i["id"] == sys.argv[2]), None)
            if it is not None:
                it["fails"] = it.get("fails", 0) + 1
                if it["fails"] >= 3:
                    it["status"] = "failed"
                    from studio import notify
                    notify.telegram(f"⚠️ A Short couldn't be posted 3 times and was skipped: {it.get('title', '')[:80]} "
                                    f"({str(e)[:150]}). The next one goes out as planned.")
                save(q)
            raise
    else:
        q = load()
        print(f"{per_week()} Shorts a week, on days {DAYS[per_week()]} (Mon=0)")
        for i in q["items"]:
            print(f"  {i['status']:9} {i['id']}  {i['title']}")
        print("due today:", (next_due() or {}).get("id"))
