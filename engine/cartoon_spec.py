"""The cartoon style's vocabulary (no drawing libraries needed: the writer and the checks use it too)."""
from engine.puppet import EMOTIONS, POSES

# where actors are (world fractions): x, feet (or desk top) y, height as a fraction of the frame, seated?
SPOTS = {
    "left": (0.27, 0.93, 0.68, False), "right": (0.73, 0.93, 0.68, False), "centre": (0.5, 0.93, 0.70, False),
    "back_left": (0.36, 0.80, 0.52, False), "back_right": (0.64, 0.80, 0.52, False),
    "desk": (0.5, 0.74, 0.64, True), "desk_left": (0.30, 0.74, 0.62, True), "desk_right": (0.70, 0.74, 0.62, True),
}
DESKS = ("desk", "desk_left", "desk_right")
LIGHTS = {"night": (0.10, 0.12, 0.32, 0.26), "evening": (0.45, 0.25, 0.15, 0.14), "dim": (0.10, 0.10, 0.18, 0.22),
          "day": (1.0, 0.97, 0.90, 0.04), "office": (0.85, 0.92, 1.0, 0.05)}
POSE_NAMES = set(POSES)
MOOD_NAMES = set(EMOTIONS)
INSERTS = {"number", "date", "chart", "code", "phone", "text"}
