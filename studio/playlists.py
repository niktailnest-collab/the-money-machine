"""Themed playlists (owner, 20 Dec 2026): every new film goes into "All stories" and into one themed playlist, so a
viewer who finishes one film is offered the next. Themes come from the films themselves (the free AI picks an
existing theme or starts a new one, at most MAX_THEMES); they live in data/playlists.json.
Never stops an upload: any problem is printed and skipped.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

FILE = os.path.join(ROOT, "data", "playlists.json")
ALL = "All stories: real people building with AI"
MAX_THEMES = 8


def load():
    try:
        return json.load(open(FILE, encoding="utf-8"))
    except (OSError, ValueError):
        return {"themes": {}, "added": {}}


def theme_for(sb, themes):
    from studio import ai
    r = ai.generate("A YouTube channel of animated true stories about people building with AI. Pick the playlist "
                    f"for this film. Existing playlists: {json.dumps(list(themes))}. Use one of them if it fits; "
                    f"otherwise name a new one (2-5 words, plain, e.g. 'Solo founders', 'AI side projects'"
                    f"{', only if fewer than ' + str(MAX_THEMES) + ' exist' if themes else ''}). "
                    f"FILM: {sb.get('title', '')} - {sb.get('subject', '')}. {sb.get('promise', '')[:200]}\n"
                    "JSON {\"playlist\": \"...\"}", want_json=True, max_tokens=200, job="bulk")
    name = str(r.get("playlist", "")).strip()[:60] if isinstance(r, dict) else ""
    if not name or (name not in themes and len(themes) >= MAX_THEMES):
        return next(iter(themes), None)
    return name


def ensure(api, pl, name):
    if name in pl["themes"]:
        return pl["themes"][name]
    body = api("POST", "https://www.googleapis.com/youtube/v3/playlists", {"part": "snippet,status"},
               {"snippet": {"title": name, "description": "Animated true stories of real people building with AI, "
                            "told exactly how they did it. Dramatised; facts from public sources."},
                "status": {"privacyStatus": "public"}})
    pid = (body if isinstance(body, dict) else json.loads(body or "{}")).get("id")
    if pid:
        pl["themes"][name] = pid
    return pid


def add(video_id, sb, api=None):
    """Files the film into "All stories" and its theme. Returns the playlist names it was added to."""
    pl, before = None, ""
    from studio import budget, youtube
    if api is None and not youtube.key() and not budget.allow("zapier", 3 * budget.ZAPIER_TASKS_PER_CALL):
        print("[playlists] skipped: Zapier's allowance this month is kept for uploads", flush=True)
        return []
    try:
        if api is None:
            api = youtube.api
        pl = load()
        before = json.dumps(pl, sort_keys=True)
        pl.setdefault("themes", {})
        done = pl.setdefault("added", {}).setdefault(video_id, [])
        try:
            theme = theme_for(sb, {k: v for k, v in pl["themes"].items() if k != ALL})
        except Exception as e:  # (no free AI today: at least "All stories"; the theme on a later run)
            print(f"[playlists] theme: {type(e).__name__}", flush=True)
            theme = None
        names = [ALL] + [n for n in [theme] if n]
        for name in names:
            if name in done:
                continue
            pid = ensure(api, pl, name)
            if not pid:
                continue
            api("POST", "https://www.googleapis.com/youtube/v3/playlistItems", {"part": "snippet"},
                {"snippet": {"playlistId": pid, "resourceId": {"kind": "youtube#video", "videoId": video_id}}})
            done.append(name)
        return done
    except Exception as e:
        print(f"[playlists] skipped: {type(e).__name__} {str(e)[:200]}", flush=True)
        return []
    finally:  # what was made is kept even when a later call fails: a retry never makes the same playlist (or
        if pl is not None and json.dumps(pl, sort_keys=True) != before:  # files the same film into one) twice
            try:
                json.dump(pl, open(FILE, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
            except OSError:
                pass
