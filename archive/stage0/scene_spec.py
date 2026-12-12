"""The Stage 0 test scene: script, cast, shots and acting, as data.

This is a made-up, clearly illustrative scene (no real company or person),
so no fact-checking is needed for the test.
"""
from character import Look
from palette import PALETTE as P

FPS = 24

CAST = {
    "maya": Look("Maya", skin="#C68B62", hair="#2B1E1A", hair_style="bun", shirt=P["cream"],
                 jacket=P["teal"], pants=P["navy"], lips="#9C4A45"),
    "raj": Look("Raj", skin="#E0AC84", hair="#4A3226", hair_style="side_part", shirt=P["white"],
                jacket=P["navy"], tie=P["coral"], pants="#2E3557", glasses=True, beard=True, build=1.1),
}

VOICES = {"narrator": "am_michael", "maya": "af_heart", "raj": "am_fenrir"}

# where each character stands (environment mark) and which way they face (+1 = right)
BLOCKING = {"maya": ("left", 1), "raj": ("right", -1)}

# each line: speaker, text, emotion of the speaker, speed, pause after (s)
LINES = [
    ("narrator", "Every big company starts with one awkward conversation.", "neutral", 0.95, 0.35),
    ("maya", "I can get hot lunch to any office in this city, in twenty minutes.", "happy", 1.0, 0.3),
    ("raj", "Twenty minutes? Everyone says that. What makes you different?", "thinking", 1.0, 0.3),
    ("maya", "We don't cook across the city. We cook next door.", "proud", 1.0, 0.25),
    ("raj", "Wait. So the kitchen moves to the customer?", "surprised", 1.05, 0.2),
    ("maya", "Exactly.", "happy", 1.0, 0.35),
    ("narrator", "One small idea. One big question. Could she prove it?", "neutral", 0.95, 0.3),
    ("maya", "Already did. Here are the numbers.", "proud", 1.0, 0.3),
    ("raj", "Okay. Now I'm listening.", "laughing", 1.0, 0.45),
    ("narrator", "And that is the moment a business really begins.", "neutral", 0.95, 1.4),
]

# Shot list: (start line index, shot) ; shot = dict(kind, target, zoom from->to, cx offset)
# target: "both" | "maya" | "raj" | "wide"
SHOTS = [
    (0, dict(target="wide", z0=1.08, z1=1.25, pan=0.0)),       # slow push-in, establishing
    (1, dict(target="maya", z0=2.05, z1=2.15, pan=0.0)),      # medium on Maya
    (2, dict(target="raj", z0=2.05, z1=2.12, pan=0.0)),       # medium on Raj
    (3, dict(target="both", z0=1.55, z1=1.62, pan=0.0)),      # two-shot
    (4, dict(target="raj", z0=2.3, z1=2.75, pan=0.0)),        # push-in close-up on Raj
    (5, dict(target="maya", z0=2.3, z1=2.35, pan=0.0)),       # Maya close
    (6, dict(target="wide", z0=1.3, z1=1.3, pan=-0.12, pan1=0.12)),  # slow parallax pan
    (7, dict(target="both", z0=1.6, z1=1.75, pan=0.0)),       # handover
    (8, dict(target="raj", z0=2.0, z1=2.2, pan=0.0)),         # Raj laughs
    (9, dict(target="wide", z0=1.5, z1=1.12, pan=0.0)),      # slow pull-out to finish
]

# Extra acting beats (relative to the start of a line, seconds):
# gesture presets are defined in animate.py
ACTING = {
    0: [("maya", 0.2, "idle"), ("raj", 0.2, "arms_crossed")],
    1: [("maya", 0.15, "present"), ("maya", 2.4, "idle")],
    2: [("raj", 0.0, "chin"), ("raj", 1.6, "open_palm"), ("maya", 1.0, "idle")],
    3: [("maya", 0.1, "point_up"), ("maya", 1.8, "proud_hands")],
    4: [("raj", 0.0, "both_open")],
    5: [("maya", 0.0, "thumb")],
    6: [("raj", 0.3, "chin"), ("maya", 0.5, "idle")],
    7: [("maya", 0.0, "step_in"), ("maya", 0.6, "give_folder"), ("raj", 1.1, "take"), ("maya", 2.0, "proud_hands")],
    8: [("raj", 0.0, "laugh_hold")],
    9: [("raj", 0.3, "idle"), ("maya", 0.2, "idle")],
}

# Reactions of the listener during each line
REACTIONS = {
    1: {"raj": "thinking"},
    2: {"maya": "neutral"},
    3: {"raj": "thinking"},
    4: {"maya": "proud"},
    5: {"raj": "happy"},
    6: {"maya": "neutral", "raj": "thinking"},
    7: {"raj": "surprised"},
    8: {"maya": "laughing"},
    9: {"maya": "happy", "raj": "happy"},
}
