"""Watch top videos - picture AND sound - and write down how they're made (owner, 20 Dec 2026: "the camera angle
and the background sound when an action is going on and other factors... learn them too, according to what works").

The strategist only had transcripts (words). This sends a public YouTube video's link to Gemini, which takes the
video's frames and audio itself (Google's documented YouTube-URL input: nothing is downloaded or re-uploaded),
and returns production notes as numbers: camera changes per minute, shot sizes, camera moves, graphics, sound
effects and what they land on, music changes, silences, text on screen.

Long films: only the first 4 minutes are watched (where viewers decide to stay, and to stay inside the free daily
limit of 8 hours of YouTube video). Shorts are watched whole. Our own public videos are watched too, so the
strategist can compare ours with theirs. The notes feed studio/strategist.py, which turns differences into style
trials (engine/style.py) that are kept or dropped by our own results like every other rule.

Key: GEMINI_WATCH_KEY if set (a second free key from another Google project, so watching never uses up the
writers' quota), else GEMINI_API_KEY.
"""
import json
import os
import re
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

LONG_WATCH_S = 240
ASK = """You are a film editor studying how this YouTube video is made: its picture AND its sound. Watch it and
count carefully. Return JSON only:
{"camera_changes_per_min": number (cuts, angle changes and new shots, together),
 "shot_sizes": {"wide": share 0-1, "medium": share, "close": share},
 "camera_moves_share": share 0-1 of shots where the camera moves (zoom, pan, push-in),
 "graphics_per_min": number (charts, counters, maps, icons, diagrams, text cards),
 "graphics_kinds": ["the kinds used most"],
 "on_screen_text": "none" | "captions" | "captions + key words" | "heavy",
 "sfx_per_min": number (whooshes, pops, impacts, clicks, risers, ambience changes),
 "sfx_on": ["what the sound effects land on: cuts, numbers appearing, reveals, actions, transitions..."],
 "music": {"changes_per_min": number, "drops_before_reveals": true|false, "under_voice_level": "low"|"medium"|"high",
           "energy": "calm"|"steady"|"driving"},
 "silences": "how and when the sound goes quiet for effect, or 'none'",
 "voice_pace": "slow"|"medium"|"fast",
 "delivery": "how the narrator explains: tone, how relatable, jokes or asides, words a young viewer uses, in one sentence",
 "reveals": "how and how often it holds back and then reveals (numbers, twists, questions it answers later)",
 "pattern_interrupts": "what breaks the rhythm to win back attention (a sudden sound, a cut to black, a zoom...)",
 "first_10_seconds": "what you see and hear in the first 10 seconds, in one sentence",
 "standout": "the one production choice that most keeps a viewer watching, in one sentence"}"""

KEYS = ("camera_changes_per_min", "camera_moves_share", "graphics_per_min", "sfx_per_min")


def key():
    return os.environ.get("GEMINI_WATCH_KEY") or os.environ.get("GEMINI_API_KEY")


last_problem = ""  # why the last watch() returned None: "nokey" | "busy" (try again later) | "unreadable"


def watch(video_id, short=False, quick=False):
    """Production notes for one public YouTube video, or None (no key, over the daily limit, unreadable).
    quick=True: one try per model and no waiting here - the strategist spreads its retries over the whole run
    (20 Dec 2026: Gemini was busy for a few minutes and only 1 of 4 videos was watched). last_problem says why
    a None came back, so a busy service is tried again later and an unwatchable video isn't."""
    global last_problem
    last_problem = "nokey"
    if not key():
        return None
    from studio import ai
    part = {"file_data": {"file_uri": f"https://www.youtube.com/watch?v={video_id}"}}
    if not short:
        part["video_metadata"] = {"start_offset": "0s", "end_offset": f"{LONG_WATCH_S}s"}
    body = {"contents": [{"parts": [part, {"text": ASK}]}],
            "generationConfig": {"responseMimeType": "application/json", "maxOutputTokens": 8000,
                                 "temperature": 0.2, "mediaResolution": "MEDIA_RESOLUTION_LOW",
                                 # (20 Dec 2026 test: answers were cut off - the model's thinking used the space)
                                 "thinkingConfig": {"thinkingLevel": "low"}}}
    import time
    import urllib.error
    try:
        names = [m for m in (ai.models("gemini") or []) if "flash" in m][:3]
    except Exception:
        names = []
    names = names or ["gemini-3.6-flash"]
    plan = [(m, a) for m in names for a in range(1 if quick else 2)]
    busy, k = False, 0
    while k < len(plan):
        model, attempt = plan[k]
        k += 1
        if attempt:
            time.sleep(40 * attempt)  # (busy or per-minute limit: the free service asks us to wait a little)
        try:
            req = urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                data=json.dumps(body).encode(), headers={"Content-Type": "application/json",
                                                         "x-goog-api-key": key(), "User-Agent": "mm"})
            r = json.loads(urllib.request.urlopen(req, timeout=180).read())
            text = "".join(p.get("text", "") for p in r["candidates"][0]["content"]["parts"])
            notes = clean(json.loads(re.sub(r"^```(json)?|```$", "", text.strip())))
            if notes:
                last_problem = ""
                return notes
            busy = True  # (an answer without the numbers: another model or a later try may do better)
        except urllib.error.HTTPError as e:
            print(f"[watcher] {video_id} with {model}: HTTP {e.code}", flush=True)
            if e.code == 400 and "thinkingConfig" in body["generationConfig"]:
                body["generationConfig"].pop("thinkingConfig")  # (a model that doesn't take that setting)
                plan.insert(k, (model, 0))
                continue
            if e.code in (429, 500, 502, 503, 504):
                busy = True
                continue
            if e.code in (400, 403, 404):  # private, removed or not watchable: no point trying again
                last_problem = "unreadable"
                return None
        except Exception as e:
            busy = True  # (timeouts, cut-off answers)
            print(f"[watcher] {video_id} with {model}: {type(e).__name__} {str(e)[:120]}", flush=True)
    last_problem = "busy" if busy else "unreadable"
    return None


def clean(n):
    """Numbers kept as numbers within sane ranges (a misread never becomes a style rule)."""
    if not isinstance(n, dict):
        return None
    out = {}
    for k, hi in (("camera_changes_per_min", 60), ("graphics_per_min", 40), ("sfx_per_min", 60)):
        try:
            out[k] = round(min(hi, max(0.0, float(n.get(k)))), 1)
        except (TypeError, ValueError):
            pass
    try:
        out["camera_moves_share"] = round(min(1.0, max(0.0, float(n.get("camera_moves_share")))), 2)
    except (TypeError, ValueError):
        pass
    sizes = n.get("shot_sizes") if isinstance(n.get("shot_sizes"), dict) else {}
    try:
        s = {k: max(0.0, float(sizes.get(k, 0))) for k in ("wide", "medium", "close")}
        tot = sum(s.values())
        if tot:
            out["shot_sizes"] = {k: round(v / tot, 2) for k, v in s.items()}
    except (TypeError, ValueError):
        pass
    for k in ("graphics_kinds", "sfx_on"):
        if isinstance(n.get(k), list):
            out[k] = [str(x)[:40] for x in n[k][:5]]
    for k in ("on_screen_text", "silences", "voice_pace", "first_10_seconds", "standout", "delivery", "reveals",
              "pattern_interrupts"):
        if isinstance(n.get(k), str):
            out[k] = n[k][:200]
    if isinstance(n.get("music"), dict):
        out["music"] = {k: n["music"][k] for k in ("changes_per_min", "drops_before_reveals", "under_voice_level",
                                                    "energy") if k in n["music"]}
    return out if any(k in out for k in KEYS) else None


def ours_now():
    """Our own current settings in the same words, measured from what the code does (engine/style.py)."""
    from engine import style
    s = style.load()
    return {"camera_changes_per_min": round(60 / s["camera_secs"], 1),
            "shot_sizes_target_close": s["close_share"], "camera_moves_share": s["glide_share"],
            "graphics_share_of_narration": s["graphics_share"], "sfx_level": s["sfx_level"],
            "whoosh_on_camera_cuts": s["cut_whoosh"]}


if __name__ == "__main__":
    print(json.dumps(watch(sys.argv[1], short="--short" in sys.argv), indent=1))
