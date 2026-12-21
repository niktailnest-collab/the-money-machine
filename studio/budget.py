"""Free allowances we must never run out of by accident (and never pay for): counted, and spread out.

Why (20 Dec 2026): YouTube's Data API gives our own project 10,000 units a day (a search costs 100, an upload
about 1,600); the Zapier plan has a monthly number of tasks (every Zapier tool call that runs an action uses some,
and uploads go through Zapier); nothing counted them. A busy week of A/B tests, playlists and channel reads could
use up Zapier's month and block the next film's upload for weeks.

data/usage.json: {"yt": {"<day>": {"<who>": units}}, "zapier": {"<month>": {"<who>": tasks}}} - every workflow
adds to its own entry, so two workflows never overwrite each other (merged by key, studio/jsonmerge.py).
- charge(service, n, who): count use.
- allow(service, n, urgent): may a call of this size go ahead? Urgent calls (uploads, labels, takedowns) always
  may; everything else (A/B tests, playlists, trend searches, reads) only while a reserve is left for uploads.
Limits come from data/settings.json ("zapier_tasks_month", "yt_units_day") with safe defaults.
"""
import datetime
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILE = os.path.join(ROOT, "data", "usage.json")
DEFAULTS = {"zapier_tasks_month": 750, "yt_units_day": 10000}  # (Zapier: a real "out of tasks" reply also stops reads)
ZAPIER_TASKS_PER_CALL = 2   # an MCP action call uses about 2 tasks
ZAPIER_RESERVE = 40         # kept back each month for uploads (a film + its Short ≈ 4 calls ≈ 8 tasks)
YT_RESERVE = 2000           # kept back each day for an upload through our own project
YT_COST = {"search": 100, "videos.insert": 1600, "thumbnails.set": 50, "videos.update": 50, "playlists.insert": 50,
           "playlistItems.insert": 50, "videos": 1, "channels": 1, "playlistItems": 1, "playlists": 1,
           "commentThreads": 1, "captions": 50}


def _now():
    return datetime.datetime.now(datetime.timezone.utc)


def limits():
    try:
        s = json.load(open(os.path.join(ROOT, "data", "settings.json")))
    except (OSError, ValueError):
        s = {}
    return {k: int(s.get(k) or v) for k, v in DEFAULTS.items()}


def load(path=None):
    try:
        d = json.load(open(path or FILE, encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _period(service, now=None):
    now = now or _now()
    return now.strftime("%Y-%m") if service == "zapier" else now.strftime("%Y-%m-%d")


def used(service, now=None, path=None):
    return sum((load(path).get(service, {}).get(_period(service, now)) or {}).values())


def charge(service, n, who="studio", now=None, path=None):
    p = path or FILE
    d = load(p)
    per = d.setdefault(service, {})
    cur = per.setdefault(_period(service, now), {})
    cur[who] = cur.get(who, 0) + n
    keep = 3 if service == "zapier" else 40  # (months / days of history)
    for k in sorted(per)[:-keep]:
        per.pop(k)
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        json.dump(d, open(p, "w", encoding="utf-8"), indent=1, sort_keys=True)
    except OSError:
        pass


def left(service, now=None, path=None):
    cap = limits()["zapier_tasks_month" if service == "zapier" else "yt_units_day"]
    return cap - used(service, now, path)


def allow(service, n, urgent=False, now=None, path=None):
    """True if a call using n units/tasks may go ahead now."""
    if urgent:
        return True
    reserve = ZAPIER_RESERVE if service == "zapier" else YT_RESERVE
    return left(service, now, path) - n >= reserve


def yt_cost(path, method="GET"):
    """Units a YouTube Data API call costs, from its path ('search', 'videos', ...) and method."""
    name = path.strip("/").split("/")[-1].split("?")[0]
    if method != "GET":
        name = {"videos": "videos.update", "playlists": "playlists.insert",
                "playlistItems": "playlistItems.insert", "set": "thumbnails.set"}.get(name, name)
    return YT_COST.get(name, 1 if method == "GET" else 50)


def summary(now=None, path=None):
    return (f"Zapier this month: {used('zapier', now, path)} of {limits()['zapier_tasks_month']} tasks; "
            f"YouTube API today: {used('yt', now, path)} of {limits()['yt_units_day']} units")
