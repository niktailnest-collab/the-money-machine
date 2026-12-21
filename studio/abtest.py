"""Thumbnail and title tests on our own films (owner, 20 Dec 2026: "I want them to learn and make better titles and
thumbnails").

Every film gets two tests, one after the other, each judged by YouTube's own numbers for our channel (impressions
and click rate from YouTube Analytics, per day):
  1. thumbnail: after the film's first days with its chosen thumbnail (A), the second thumbnail we made (B) runs
     for a week. The one people clicked more stays.
  2. title: then, with the winning thumbnail, a second honest title (B: same facts, written using our title
     lessons) runs for a week against the original (A). The better one stays.
A window needs enough impressions to mean something; a quiet one runs longer (up to 2 weeks) and, if it's still
too small, the test ends "not enough data" and the original comes back. Clicks only count if people kept watching
(a title that wins clicks but loses watch time is clickbait, and loses). Each result is written as a plain lesson
into data/thumb_lessons.json or data/title_lessons.json - which the thumbnail planner and the title writer read.

python studio/abtest.py     (daily, .github/workflows/abtest.yml)
"""
import datetime
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

MIN_DAYS_A = 4         # days the original runs before a test starts
WINDOW = 7             # days per side
MAX_WINDOW = 14
MIN_IMPRESSIONS = 150  # per side, for a result
WIN_BY = 1.10          # B must beat A's click rate by 10%...
WATCH_KEEP = 0.9       # ...without losing more than 10% of average watch time
TITLE_LESSONS = os.path.join(ROOT, "data", "title_lessons.json")
THUMB_LESSONS = os.path.join(ROOT, "data", "thumb_lessons.json")


def day(s):
    return datetime.date.fromisoformat(str(s)[:10])


def reach(tok, vid, start, end):
    """(impressions, click rate %, average % watched) for the video between two dates."""
    from studio import reach as R
    from studio.analytics import query
    imp, ctr = R.window(vid, start, end)  # (YouTube's daily reach reports: studio/reach.py)
    w = query(tok, startDate=start.isoformat(), endDate=end.isoformat(), filters=f"video=={vid}",
              metrics="averageViewPercentage")
    watch = (w[0].get("averageViewPercentage") or 0) if w else 0
    return imp, ctr, watch


def current_thumb(v, sb):
    """The thumbnail option on YouTube now: a test's winner, else the owner's pick, else the one the AI chose
    (upload.py sends thumbnail.png = thumb_choice.json "chosen" when the owner picked none)."""
    try:
        chosen = json.load(open(os.path.join(ROOT, "episodes", v["slug"], "thumb_choice.json"))).get("chosen")
    except (OSError, ValueError, AttributeError):
        chosen = None
    return str(v.get("thumb_option") or sb.get("thumbnail_pick") or chosen or "1")


def other_thumb(v, sb, st):
    """The public link of the film's other thumbnail option, or None."""
    from studio import zapier
    tag = (st.get("videos", {}).get(v["slug"]) or {}).get("thumbs_tag")
    used = current_thumb(v, sb)
    alt = "2" if used == "1" else "1"
    for ext in ("jpg", "png"):
        try:
            return zapier.public_url(f"thumbnail_{alt}.{ext}", tag), alt
        except Exception:
            continue
    return None, alt


def alt_title(v, sb):
    """A second honest title: same facts (numbers only from the film), written with our title lessons."""
    from studio import ai, remake, strategist
    lessons = json.load(open(TITLE_LESSONS)) if os.path.exists(TITLE_LESSONS) else []
    r = ai.generate(f"Our film's YouTube title is: \"{v['title']}\". Write ONE different title for a fair test: same "
                    "story and facts, honest (no clickbait, nothing the film doesn't show), at most 70 characters, "
                    "and as clickable as you can make it. "
                    f"What we've learned about our titles: {json.dumps(lessons[-6:])}. {strategist.notes('title')}\n"
                    f"What the film covers: {' '.join(sb.get('recap') or [])[:1200]}\n{remake.RULES}\n"
                    "JSON {\"title\": \"...\"}", want_json=True, max_tokens=300)
    t = str(r.get("title", "")).strip()[:100] if isinstance(r, dict) else ""
    if not t or t == v["title"] or not remake.digits(t) <= remake.said(sb):
        return None
    return t


def set_title(v, title):
    """Changes only the title: everything else in the video's details is read first and sent back unchanged."""
    from studio import zapier
    cur = zapier.youtube_get("https://www.googleapis.com/youtube/v3/videos",
                             {"part": "snippet", "id": v["youtube_id"]})
    sn = ((cur.get("items") or [{}])[0]).get("snippet") or {}
    if not sn.get("description"):
        raise RuntimeError("couldn't read the video's details, so its title wasn't changed")
    keep = {k: sn[k] for k in ("description", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage")
            if k in sn}
    zapier.youtube_api("PUT", "https://www.googleapis.com/youtube/v3/videos", {"part": "snippet"},
                       {"id": v["youtube_id"], "snippet": dict(keep, title=title[:100])})


def set_thumb(v, url):
    from studio import zapier
    zapier._write("upload_video_thumbnail", "youtube_update_video_thumbnail",
                  {"video_id": v["youtube_id"], "thumbnail": url})


def option(slug, n):
    """Thumbnail option n of a film (episodes/<slug>/thumb_choice.json), or {}."""
    try:
        ch = json.load(open(os.path.join(ROOT, "episodes", slug, "thumb_choice.json"), encoding="utf-8"))
        return next((o for o in ch.get("options", []) if str(o.get("n")) == str(n)), {})
    except (OSError, ValueError):
        return {}


def looks(slug, n):
    """What a thumbnail option looked like, in the planner's own words (a lesson must say what won, not a number)."""
    o = option(slug, n)
    bits = [f"{o[k]}".replace("_", " ") for k in ("layout", "emotion", "light") if o.get(k)]
    if o.get("words"):
        bits.append(f"words \"{o['words']}\"")
    return ", ".join(bits) or f"option {n}"


def lesson(path, text):
    old = json.load(open(path)) if os.path.exists(path) else []
    if text not in old:
        json.dump((old + [text])[-12:], open(path, "w"), indent=1, ensure_ascii=False)


def step(v, tok, st, today, act=True):
    """Moves one film's tests on by a day. Returns a line for the owner when something changed, else None."""
    # (a film scheduled to go public later is tested from the day it really went public, not the upload day)
    t = v.setdefault("test", {"stage": "thumbnail", "phase": "A", "since": max(
        str(v.get("published") or v.get("made"))[:10], str(v.get("publish_at") or "")[:10])})
    if t.get("stage") == "done" or v.get("taken_down"):
        return None
    sb = json.load(open(os.path.join(ROOT, "episodes", v["slug"], "storyboard.json"), encoding="utf-8"))
    since = day(t["since"])
    if t["phase"] == "A":
        if (today - since).days < MIN_DAYS_A:
            return None
        from studio import budget  # (20 Dec 2026) a new test waits while Zapier's month is nearly used up:
        if act and not budget.allow("zapier", 2 * budget.ZAPIER_TASKS_PER_CALL):  # uploads come first
            print(f"[abtest] {v['slug']}: Zapier allowance kept for uploads; the test starts later", flush=True)
            return None
        if t["stage"] == "thumbnail":
            url, alt = other_thumb(v, sb, st)
            if not url:
                t.update(stage="title", phase="A", since=today.isoformat(), thumbnail="no second thumbnail")
                return None
            t["b"] = {"thumb_url": url, "option": alt,
                      "orig": current_thumb(v, sb)}
            if act:
                set_thumb(v, url)
        else:
            title = alt_title(v, sb)
            if not title:
                t.update(stage="done", title="no honest second title")
                return None
            t["b"], t["a_title"] = {"title": title}, v["title"]
            if act:
                set_title(v, title)
        t["a_window"] = [since.isoformat(), (today - datetime.timedelta(days=1)).isoformat()]
        t.update(phase="B", since=today.isoformat())
        what = f"thumbnail option {t['b']['option']}" if t["stage"] == "thumbnail" else f"title \"{t['b']['title']}\""
        return f"🧪 {v['title'][:60]}: testing {what} for a week against the original."
    # phase B: decide when there's enough data (or time is up)
    days_b = (today - since).days
    if days_b < WINDOW:
        return None
    a0, a1 = map(day, t["a_window"])
    ia, ca, wa = reach(tok, v["youtube_id"], max(a0, a1 - datetime.timedelta(days=days_b - 1)), a1)
    ib, cb, wb = reach(tok, v["youtube_id"], since, today - datetime.timedelta(days=1))
    if min(ia, ib) < MIN_IMPRESSIONS and days_b < MAX_WINDOW:
        return None  # (too few people saw it yet: let it run longer)
    stage = t["stage"]
    if min(ia, ib) < MIN_IMPRESSIONS:
        verdict = "not enough data"
    elif cb >= ca * WIN_BY and wb >= wa * WATCH_KEEP:
        verdict = "B"
    else:
        verdict = "A"
    t.setdefault("results", {})[stage] = {"verdict": verdict, "a": [ia, ca, wa], "b": [ib, cb, wb]}
    if verdict != "B" and act:  # back to the original
        if stage == "thumbnail":
            url, _ = other_thumb(v, sb, st)  # (the original is the other one of the pair)
            cur = current_thumb(v, sb)
            try:
                from studio import zapier
                orig = None
                for ext in ("jpg", "png"):
                    try:
                        orig = zapier.public_url(f"thumbnail_{cur}.{ext}",
                                                 (st.get("videos", {}).get(v["slug"]) or {}).get("thumbs_tag"))
                        break
                    except Exception:
                        continue
                if orig:
                    set_thumb(v, orig)
            except Exception as e:
                print(f"[abtest] restoring the thumbnail: {type(e).__name__}", flush=True)
        else:
            set_title(v, v["title"])
    if verdict == "B" and stage == "title":
        v["title"] = t["b"]["title"]
    if verdict == "B" and stage == "thumbnail":
        v["thumb_option"] = t["b"]["option"]
        o = option(v["slug"], t["b"]["option"])  # (its clicks from now on teach the planner about this recipe)
        if o:
            v["thumb"] = {k: o[k] for k in ("layout", "emotion", "text", "light", "accent") if k in o}
    if verdict != "not enough data":
        win = "the new one" if verdict == "B" else "the original"
        if stage == "title":
            lesson(TITLE_LESSONS, f"Title test ({v['slug']}): new \"{t['b']['title']}\" {cb:.1f}% clicks vs original "
                                  f"\"{t.get('a_title', '')}\" {ca:.1f}% (watch {wb:.0f}% vs {wa:.0f}%): {win} won.")
        else:
            a_opt = t["b"].get("orig") or current_thumb(v, sb)
            lesson(THUMB_LESSONS, f"Thumbnail test ({v['slug']}): new ({looks(v['slug'], t['b']['option'])}) "
                                  f"{cb:.1f}% clicks vs original ({looks(v['slug'], a_opt)}) {ca:.1f}% "
                                  f"(watch {wb:.0f}% vs {wa:.0f}%): {win} won.")
    nxt = "title" if stage == "thumbnail" else None
    if nxt:
        t.update(stage=nxt, phase="A", since=today.isoformat())
    else:
        t["stage"] = "done"
    if verdict == "not enough data":
        return f"🧪 {v['title'][:60]}: {stage} test ended without enough viewers to tell; the original stays."
    return (f"🧪 {v['title'][:60]}: {stage} test - {'the new one' if verdict == 'B' else 'the original'} won "
            f"({cb:.1f}% vs {ca:.1f}% clicks). Lesson saved for the next films.")


def main():
    from studio import variety, notify
    from studio.analytics import token
    tok = token()
    if not tok:
        print("[abtest] YouTube Analytics isn't connected: skipped", flush=True)
        return
    try:
        from studio import reach as R
        print(f"[abtest] reach reports read: {R.update(tok)}", flush=True)
    except Exception as e:
        print(f"[abtest] reach reports: {type(e).__name__} {str(e)[:200]}", flush=True)
    st = json.load(open(os.path.join(ROOT, "data", "state.json")))
    led = variety.load_ledger()
    today = datetime.date.today()
    news = []
    for v in led["videos"]:
        if v.get("kind", "long") not in ("long", "film") or not v.get("youtube_id"):
            continue
        if not os.path.exists(os.path.join(ROOT, "episodes", v["slug"], "storyboard.json")):
            continue
        try:
            line = step(v, tok, st, today)
        except Exception as e:  # (one film's test never stops the others)
            print(f"[abtest] {v['slug']}: {type(e).__name__} {str(e)[:200]}", flush=True)
            line = None
        if line:
            news.append(line)
    variety.save_ledger(led)
    if news:
        notify.telegram("\n".join(news))


def check():
    """Can we read the numbers the tests need? Writes ops/ABTEST_RESULT (numbers only)."""
    from studio import variety
    from studio.analytics import token
    tok, out = token(), [datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds")]
    try:
        from studio import reach as R
        n = R.update(tok)
        r = R.load()
        out.append(f"reach job: {r.get('job')} ({r.get('report_type')}), new files read: {n}, "
                   f"videos with data: {len(r['videos'])}")
    except Exception as e:
        body = ""
        try:
            body = e.read().decode()[:400]
        except Exception:
            pass
        out.append(f"reach: FAILED {type(e).__name__} {body or str(e)[:200]}")
    for v in variety.load_ledger()["videos"]:
        if v.get("youtube_id"):
            try:
                out.append(f"{v['slug']}: impressions, click %, watch % = "
                           f"{reach(tok, v['youtube_id'], day(v.get('published') or v['made']), datetime.date.today())}")
            except Exception as e:
                body = ""
                try:
                    body = e.read().decode()[:400]
                except Exception:
                    pass
                out.append(f"{v['slug']}: FAILED {type(e).__name__} {body or str(e)[:150]}")

    open(os.path.join(ROOT, "ops", "ABTEST_RESULT"), "w").write("\n".join(out) + "\n")


if __name__ == "__main__":
    if "check" in open(os.path.join(ROOT, "ops", "ABTEST")).read() if os.path.exists(os.path.join(ROOT, "ops", "ABTEST")) \
            and os.environ.get("GITHUB_EVENT_NAME") == "push" else False:
        check()
    else:
        main()
