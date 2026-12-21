"""The cartoon style's vocabulary (no drawing libraries needed: the writer and the checks use it too)."""
from engine.puppet import EMOTIONS, POSES

# where actors are (world fractions): x, feet (or desk top) y, height as a fraction of the frame, seated?
SPOTS = {
    # (21 Dec 2026: people about 15% smaller - they were taller than the painted rooms' doors and windows allowed)
    "left": (0.27, 0.94, 0.58, False), "right": (0.73, 0.94, 0.58, False), "centre": (0.5, 0.94, 0.60, False),
    "back_left": (0.36, 0.82, 0.45, False), "back_right": (0.64, 0.82, 0.45, False),
    "desk": (0.5, 0.78, 0.55, True), "desk_left": (0.30, 0.78, 0.54, True), "desk_right": (0.70, 0.78, 0.54, True),
}
DESKS = ("desk", "desk_left", "desk_right")
LIGHTS = {"night": (0.10, 0.12, 0.32, 0.26), "evening": (0.45, 0.25, 0.15, 0.14), "dim": (0.10, 0.10, 0.18, 0.22),
          "day": (1.0, 0.97, 0.90, 0.04), "office": (0.85, 0.92, 1.0, 0.05)}
try:  # gestures the studio built for itself (engine/extras): merged here, once the engine is fully loaded
    from engine import extras as _X
    for _k, _m in _X.load()["poses"].items():
        _h = _m.HANDS if isinstance(_m.HANDS, dict) else {}
        if _k not in POSES and all(isinstance(_h.get(c), (int, float)) for c in ("lx", "ly", "rx", "ry")):
            POSES[_k] = {**{"tilt": 0, "lean": 0}, **{c: v for c, v in _h.items() if isinstance(v, (int, float))}}
except Exception as _e:
    print(f"[cartoon_spec] extras: {type(_e).__name__}", flush=True)
POSE_NAMES = set(POSES)
MOOD_NAMES = set(EMOTIONS)
INSERTS = {"number", "date", "chart", "code", "phone", "text"}
