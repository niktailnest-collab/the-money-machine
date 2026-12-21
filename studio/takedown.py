"""/takedown <video or person> [| reason]: a real person asks to be removed, or a fact must be corrected.

Owner, by Telegram (20 Dec 2026). In one step:
1. every video of ours about that person (the film and its Short, also ones scheduled to go public) is made
   PRIVATE on YouTube through the same Zapier connection the uploads use (nothing is deleted: the owner can fix
   and re-publish a corrected film by hand, or delete it in YouTube Studio);
2. Shorts of that film still waiting in the Shorts calendar are cancelled, and a film about them still being made
   is stopped;
3. the person is marked "never again" in data/people.json, so no search, pick or /make brings them back;
4. the owner is told exactly what happened (and what couldn't be done yet: a failed YouTube call is retried by the
   conductor every hour until it works).
A/B tests skip taken-down videos.
"""
import datetime
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def parse(arg):
    """'Tony Dinh | asked to be removed' -> ('Tony Dinh', 'asked to be removed')."""
    parts = re.split(r"\s*(?:\||\s-\s|\bbecause\b|\breason:)\s*", arg.strip(), maxsplit=1)
    target = parts[0].strip()
    reason = parts[1].strip() if len(parts) > 1 and parts[1].strip() else "the person asked to be removed"
    return target, reason


def matches(st, ledger, target):
    """(ledger videos, state slugs, person name) this target means: a slug, a YouTube id, words of a title, or a
    person's name written any way (studio/people.py)."""
    from studio import people
    t = target.lower().strip()
    words = set(re.findall(r"[a-z0-9_-]+", t))
    vids, person = [], None
    for v in ledger.get("videos", []):
        reg = {"people": [{"name": v.get("subject", ""), "products": []}]}
        if v.get("slug") in words or (v.get("youtube_id") and v["youtube_id"].lower() in words) or \
                (len(t) >= 6 and t in str(v.get("title", "")).lower()) or \
                (v.get("subject") and people.find(reg, target)):
            vids.append(v)
            person = person or v.get("subject")
    films = {v["slug"] for v in vids}
    for v in ledger.get("videos", []):  # the film's Short(s) go with it
        if v not in vids and any(str(v.get("slug", "")).startswith(f + "-") for f in films):
            vids.append(v)
    slugs = []
    for slug, v in (st.get("videos") or {}).items():
        reg = {"people": [{"name": v.get("name", ""), "products": [v.get("product", "")]}]}
        if slug in words or slug in films or (v.get("kind", "long") == "long" and v.get("name")
                                               and people.find(reg, target)):
            slugs.append(slug)
            person = person or v.get("name")
    return vids, slugs, person or target


def make_private(api, vid):
    api("PUT", "https://www.googleapis.com/youtube/v3/videos", {"part": "status"},
        {"id": vid, "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False,
                               "containsSyntheticMedia": True, "embeddable": True}})


def run(st, ledger, arg, api=None, queue=None, people_path=None, today=None):
    """Does the takedown. Returns the owner's message. Changes st, ledger, queue (dict) and the registry."""
    from studio import people
    day = (today or datetime.date.today()).isoformat()
    target, reason = parse(arg)
    if not target:
        return "Send it like this: /takedown Tony Dinh | asked to be removed"
    vids, slugs, person = matches(st, ledger, target)
    if api is None:
        from studio.zapier import youtube_api as api
    done, failed = [], []
    for v in vids:
        if not v.get("youtube_id") or v.get("taken_down"):
            continue
        try:
            make_private(api, v["youtube_id"])
            v["taken_down"] = day
            v.pop("takedown_pending", None)
            done.append(v.get("title") or v["slug"])
        except Exception as e:
            v["takedown_pending"] = reason[:200]
            failed.append(f"{v.get('title') or v['slug']} ({type(e).__name__})")
        v["takedown_reason"] = reason[:200]
    stopped = []
    for slug in slugs:
        v = st["videos"][slug]
        if v.get("step") not in ("done", "stopped"):
            v.update(step="stopped", waiting=None, note=f"takedown: {reason}"[:200])
            stopped.append(v.get("title") or slug)
    cancelled = 0
    films = {v["slug"] for v in vids} | set(slugs)
    for it in (queue or {}).get("items", []):
        if it.get("film") in films and it.get("status") == "queued":
            it["status"] = "cancelled"
            cancelled += 1
    reg = people.load(people_path)
    people.mark_never(reg, person, reason, day)
    people.save(reg, people_path)
    lines = [f"🛡 Takedown for {person} ({reason}):"]
    lines += [f"• made private on YouTube: {t}" for t in done]
    lines += [f"• couldn't reach YouTube yet for: {t} - I'll keep trying every hour" for t in failed]
    lines += [f"• stopped the film being made: {t}" for t in stopped]
    if cancelled:
        lines.append(f"• cancelled {cancelled} Short(s) waiting in the calendar")
    if not (done or failed or stopped):
        lines.append("• no video of ours was found about them")
    lines.append(f"• {person} is marked 'never again': no story search, pick or /make will bring them back.")
    lines.append("Nothing was deleted: to correct a fact, fix it and re-publish by hand in YouTube Studio, or delete "
                 "the video there.")
    return "\n".join(lines)


def retry_pending(ledger, api=None):
    """Videos whose takedown couldn't reach YouTube: tried again. Returns the titles now private."""
    if api is None:
        from studio.zapier import youtube_api as api
    out = []
    for v in ledger.get("videos", []):
        if v.get("takedown_pending") and v.get("youtube_id") and not v.get("taken_down"):
            try:
                make_private(api, v["youtube_id"])
                v["taken_down"] = datetime.date.today().isoformat()
                v.pop("takedown_pending", None)
                out.append(v.get("title") or v["slug"])
            except Exception as e:
                print(f"[takedown] {v['slug']}: still failing ({type(e).__name__})", flush=True)
    return out
