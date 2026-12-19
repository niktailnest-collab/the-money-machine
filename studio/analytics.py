"""Weekly learning loop: read each published video's results from YouTube Analytics, learn what works, report.

For every video in data/videos.json that has a youtube_id:
  - views, average % watched, click-through rate on thumbnails, subscribers gained
  - the retention curve; the biggest drops are matched to the video's beats (data/timelines/<slug>.json) and turned
    into "lessons" (e.g. "viewers leave during long narrator-only stretches") that the script writer must follow
Then studio/variety.learn() turns results into scores per format choice, so the next recipe leans towards what
works while still exploring. The owner gets a short Telegram report.

Needs GitHub Secrets YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN (set up in Stage 8). Without them it only
sends the format report.
"""
import datetime
import json
import os
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import variety  # noqa: E402
from studio.notify import ask_ai, telegram  # noqa: E402


LESSONS_T = os.path.join(ROOT, "data", "thumb_lessons.json")


def token():
    cid, sec, ref = (os.environ.get(k) for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"))
    if not (cid and sec and ref):
        return None
    data = urllib.parse.urlencode({"client_id": cid, "client_secret": sec, "refresh_token": ref,
                                   "grant_type": "refresh_token"}).encode()
    try:
        return json.loads(urllib.request.urlopen("https://oauth2.googleapis.com/token", data=data, timeout=30).read())[
            "access_token"]
    except urllib.error.HTTPError as e:  # Google's reason (e.g. invalid_grant: the refresh token was revoked/expired)
        try:
            why = json.loads(e.read())
        except Exception:
            why = {}
        raise RuntimeError(f"YouTube keys refused: {why.get('error')} - {why.get('error_description', '')}") from None


def query(tok, **params):
    url = "https://youtubeanalytics.googleapis.com/v2/reports?" + urllib.parse.urlencode(
        {"ids": "channel==MINE", **params})
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {tok}"})
    r = json.loads(urllib.request.urlopen(req, timeout=60).read())
    cols = [c["name"] for c in r.get("columnHeaders", [])]
    return [dict(zip(cols, row)) for row in r.get("rows", [])]


def results_for(tok, vid, published):
    start, end = published, datetime.date.today().isoformat()
    base = query(tok, startDate=start, endDate=end, filters=f"video=={vid}",
                 metrics="views,averageViewPercentage,averageViewDuration,subscribersGained,likes,comments")
    reach = []
    try:
        reach = query(tok, startDate=start, endDate=end, filters=f"video=={vid}",
                      metrics="videoThumbnailImpressions,videoThumbnailImpressionsClickRate")
    except Exception as e:  # reach metrics are not available for every channel or date range
        print(f"[analytics] reach for {vid}: {type(e).__name__}", flush=True)
    curve = query(tok, startDate=start, endDate=end, dimensions="elapsedVideoTimeRatio",
                  filters=f"video=={vid};audienceType==ORGANIC", metrics="audienceWatchRatio,relativeRetentionPerformance")
    b = base[0] if base else {}
    views = b.get("views", 0) or 0
    return {"views": views, "avg_view_pct": b.get("averageViewPercentage", 0), "avg_view_s": b.get("averageViewDuration", 0),
            "subs_per_1k": 1000 * (b.get("subscribersGained", 0) or 0) / max(1, views),
            "likes": b.get("likes", 0), "comments": b.get("comments", 0),
            "ctr": (reach[0].get("videoThumbnailImpressionsClickRate", 0) if reach else 0),
            "impressions": (reach[0].get("videoThumbnailImpressions", 0) if reach else 0),
            "retention": [[c["elapsedVideoTimeRatio"], c["audienceWatchRatio"]] for c in curve],
            "updated": datetime.date.today().isoformat()}


def on_screen(b, sb):
    """What the viewer saw in one beat, in words: who spoke, how many lines, the drawn scene's people and graphics."""
    lines = b.get("lines", [])
    ids = [l[0] if isinstance(l, (list, tuple)) else l for l in lines]
    by_id = {l.get("id"): l for l in sb.get("lines", [])} if isinstance(sb.get("lines"), list) else {}
    spk = [by_id.get(i, {}).get("spk") for i in ids]
    narr = sum(1 for s in spk if s in (None, "narr"))
    parts = [f"{len(ids)} lines: {narr} narration, {len(ids) - narr} dialogue", f"music {b.get('mood')}"]
    sc = b.get("scene") if isinstance(b.get("scene"), dict) else {}
    if sc:
        parts.append(f"{len(sc.get('who') or {})} people on screen")
        shows = sc.get("shows") or {}
        parts.append(f"graphics: {', '.join(sorted({s.get('kind', '?') for s in shows.values()}))}" if shows
                     else "no graphics, only people talking")
    elif any(str(s).startswith("call:") for s in b.get("shots", [])):
        parts.append("call scene")
    return "; ".join(parts)


def drop_lessons(video, res):
    """Find the steepest drops in the retention curve (after the first 5%) and describe what was on screen."""
    tl_path = os.path.join(ROOT, "data", "timelines", f"{video['slug']}.json")
    curve = res.get("retention", [])
    if len(curve) < 20 or not os.path.exists(tl_path):
        return None
    tl = json.load(open(tl_path))
    total = tl[-1]["t1"]
    try:
        sb = json.load(open(os.path.join(ROOT, "episodes", video["slug"], "storyboard.json"), encoding="utf-8"))
    except (OSError, ValueError):
        sb = {}
    drops = sorted(((curve[i][1] - curve[i + 1][1], curve[i][0]) for i in range(len(curve) - 1)
                    if curve[i][0] > 0.05), reverse=True)[:3]
    where = []
    for d, ratio in drops:
        t = ratio * total
        b = next((b for b in tl if b["t0"] <= t < b["t1"]), None)
        if b:
            where.append(f"at {int(t // 60)}:{int(t % 60):02d} ({on_screen(b, sb)}): {d:.1%} of viewers left")
    if not where:
        return None
    return ask_ai("A YouTube video lost viewers at these moments:\n" + "\n".join(where) +
                  f"\nThe video's format: {json.dumps(video['recipe'])}.\nWrite ONE short, concrete rule (max 20 words) "
                  "for the script writer to avoid this next time. No preamble.", max_tokens=80)


def thumb_lessons(led):
    """Compare the best and worst thumbnails by click score and write 1-2 lessons with the reason why."""
    from studio import ai
    vids = sorted([v for v in led["videos"] if v.get("results", {}).get("thumb_score") is not None
                   and os.path.exists(os.path.join(ROOT, "data", "thumbs", f"{v['slug']}.jpg"))],
                  key=lambda v: v["results"]["thumb_score"])
    if len(vids) < 3:
        return None
    pick = [vids[-1], vids[-2], vids[0], vids[1]] if len(vids) >= 4 else [vids[-1], vids[0]]
    imgs = [open(os.path.join(ROOT, "data", "thumbs", f"{v['slug']}.jpg"), "rb").read() for v in pick]
    info = [{"n": i, "title": v["title"], "thumbnail": v.get("thumb"), "ctr": v["results"].get("ctr"),
             "avg_view_pct": v["results"].get("avg_view_pct"), "score": v["results"]["thumb_score"]}
            for i, v in enumerate(pick)]
    old = json.load(open(LESSONS_T)) if os.path.exists(LESSONS_T) else []
    r = ai.generate("These are our channel's best and worst YouTube thumbnails by click score (score already "
                    "discounts clicks where viewers left early). Data: " + json.dumps(info) +
                    f"\nLessons we already have: {json.dumps(old[-8:])}\nWrite 1-2 NEW short lessons for the next "
                    "thumbnails, each with the reason (what the viewer sees or feels). Must stay honest - no lessons "
                    "that push misleading pictures. JSON {\"lessons\": [\"...\"]}", want_json=True, images=imgs,
                    max_tokens=400)
    new = [x for x in r.get("lessons", []) if isinstance(x, str) and x not in old]
    json.dump((old + new)[-12:], open(LESSONS_T, "w"), indent=1)
    return new


def main():
    led = variety.load_ledger()
    tok = None
    try:
        tok = token()
    except Exception as e:
        print(f"[analytics] YouTube sign-in failed: {type(e).__name__}", flush=True)
        from studio import notify  # learning from results is paused until the key works again: say so plainly
        notify.telegram(f"⚠️ YouTube refused the studio's stats key ({str(e)[:160]}). Films are still made and "
                        "uploaded, but learning from your channel's numbers is paused until the key is renewed "
                        "(docs/YOUTUBE_SETUP.md: YT_REFRESH_TOKEN).")
    if tok:
        for v in led["videos"]:
            if not v.get("youtube_id"):
                continue
            try:
                v["results"] = results_for(tok, v["youtube_id"], v.get("published", v["made"]))
                if v.get("kind", "long") != "long":
                    continue  # Shorts: their results feed tool_shorts' format learning, not the film lessons
                lesson = drop_lessons(v, v["results"])
                if lesson and lesson.strip() not in led.setdefault("lessons", []):
                    led["lessons"].append(lesson.strip())
            except Exception as e:
                print(f"[analytics] {v['slug']}: {type(e).__name__} {e}", flush=True)
    led = variety.learn(led)
    from studio import thumb_plan
    led = thumb_plan.learn(led)
    variety.save_ledger(led)
    try:
        tl = thumb_lessons(led)
    except Exception as e:
        tl = None
        print(f"[analytics] thumbnail lessons: {type(e).__name__} {e}", flush=True)
    lines = ["Weekly channel report"]
    for v in led["videos"]:
        r = v.get("results", {})
        if r.get("views"):
            lines.append(f"- {v['title']}: {r['views']} views, {r.get('avg_view_pct', 0):.0f}% watched, "
                         f"CTR {r.get('ctr', 0):.1f}%, score {r.get('score', '-')}")
    if len(lines) == 1:
        lines.append("No YouTube results yet (channel not connected or nothing published). Formats used so far:")
        lines += [f"- {v['title']}: {', '.join(v['recipe'].values())}" for v in led["videos"]]
    sc = thumb_plan.thumb_scores(led)
    lines += ["", "Thumbnails - best so far: " + ", ".join(
        f"{d} '{max(o, key=lambda k: o[k][0] / sum(o[k]))}'" for d, o in sc.items())]
    if tl:
        lines += ["New thumbnail lessons: " + " | ".join(tl)]
    lines += ["", variety.report(led), "", "Next video's suggested format:"]
    nxt = variety.choose(led)
    lines += [f"- {d}: {o}" for d, o in nxt.items()]
    msg = "\n".join(lines)
    print(msg)
    telegram(msg)


if __name__ == "__main__":
    main()
