"""The film's style settings that the studio can tune by itself (camera, sound, graphics).

Defaults are what the owner approved on 19 Dec 2026. The strategist may try ONE change at a time (a playbook rule in
area "style" with "knobs"); while that rule is on trial or kept, its values win. When a trial is dropped (our
results didn't improve), its values simply stop applying - so a bad change undoes itself. Every value is held
inside safe bounds, whatever an AI proposes.
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DEFAULTS = {
    "camera_secs": 4.2,     # a new camera set-up about this often inside long lines
    "close_share": 0.5,     # how often a speaking character gets a close-up rather than a two-shot
    "glide_share": 0.35,    # how often the camera moves to the next set-up instead of cutting
    "graphics_share": 0.67, # share of narration lines that get an explainer graphic
    "sfx_level": 0.7,       # loudness of sound effects under the voice
    "cut_whoosh": 0.0,      # chance of a soft whoosh on a camera cut
}
BOUNDS = {"camera_secs": (2.5, 6.5), "close_share": (0.2, 0.75), "glide_share": (0.1, 0.7),
          "graphics_share": (0.4, 0.9), "sfx_level": (0.35, 1.0), "cut_whoosh": (0.0, 0.5)}
DESCRIBE = {"camera_secs": "seconds between camera changes", "close_share": "share of close-ups when someone talks",
            "glide_share": "share of camera moves instead of cuts", "graphics_share": "share of narration with a graphic",
            "sfx_level": "sound-effect loudness 0-1", "cut_whoosh": "chance of a whoosh on a camera cut"}


def bounded(knobs):
    out = {}
    for k, v in (knobs or {}).items():
        if k in BOUNDS:
            try:
                lo, hi = BOUNDS[k]
                out[k] = round(min(hi, max(lo, float(v))), 2)
            except (TypeError, ValueError):
                pass
    return out


def load():
    s = dict(DEFAULTS)
    try:
        pb = json.load(open(os.path.join(ROOT, "data", "playbook.json"), encoding="utf-8"))
        for r in pb.get("rules", []):  # oldest first, so the newest active trial wins
            if r.get("area") == "style" and r.get("status") in ("trial", "kept"):
                s.update(bounded(r.get("knobs")))
    except (OSError, ValueError):
        pass
    return s


def of(sb):
    """The settings a film was written with (frozen in its storyboard when the script was made, so its results
    judge the settings it really used); the current ones for an older storyboard without them."""
    k = (sb or {}).get("style_knobs") if isinstance(sb, dict) else None
    return dict(DEFAULTS, **bounded(k)) if isinstance(k, dict) else load()
