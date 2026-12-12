"""Talking-scene test v2: same conversation, directed like a film.

Faces only talk on screen in front-facing close-ups (animated with LivePortrait).
Other lines are staged so the mouth isn't needed: speaker seen from behind,
or the listener's reaction while the speaker's voice continues.
"""

STYLE = ("storybook gouache painting, visible brush strokes, soft painterly shapes, warm muted colours, "
         "children's picture book illustration")
MIRA = "a 12 year old girl with two long black braids, beige fur-collared coat, red scarf"
TOMAS = ("an old lamplighter man, clean-shaven face, white sideburns, kind wrinkled face, dark green long coat, "
         "brown flat cap")

REFS = {
    "mira": f"{STYLE}, portrait of {MIRA}, front view, gentle expression, simple warm background",
    "tomas": f"{STYLE}, portrait of {TOMAS}, front view, gentle smile, simple warm background",
}

# id: (reference character or None, prompt)
SHOTS = {
    "s1_wide": (None, f"{STYLE}, wide shot of a rainy night old town street, an old lamplighter on a ladder "
                      "lighting a street lamp, a small girl with black braids and a red scarf watching from "
                      "below, glowing lamps, wet cobblestones"),
    "s2_mira_ask": ("mira", f"{STYLE}, close-up of {MIRA}, face looking at the viewer, curious, rainy night, "
                            "warm lamp light on her face, blurred street lamps behind"),
    "s3_tomas_back": (None, f"{STYLE}, an old lamplighter in a dark green long coat and brown flat cap seen from "
                            "behind, standing on a ladder lighting a glowing street lamp, rainy night, warm glow"),
    "s4_mira_listen": ("mira", f"{STYLE}, close-up of {MIRA}, face looking at the viewer, listening with "
                               "surprise, eyebrows raised, rainy night, warm lamp light"),
    "s5_mira_wow": ("mira", f"{STYLE}, close-up of {MIRA}, face looking at the viewer, excited, eyes wide, "
                            "rainy night, warm lamp light"),
    "s6_tomas_cu": ("tomas", f"{STYLE}, close-up of {TOMAS}, face looking at the viewer, warm smile, "
                             "rainy night, lamp glow behind"),
    "s7_mira_smile": ("mira", f"{STYLE}, medium shot of {MIRA}, big hopeful smile, holding a small glowing "
                              "paper lantern, rainy night street with glowing lamps behind her"),
}

# speaker, text, shot, face mode (None | "speak" | "listen"), camera (z0, z1, pan0, pan1), extras
LINES = [
    ("narrator", "The next evening, Mira went looking for the old lamplighter.", "s1_wide", None,
     (1.0, 1.1, -0.02, 0.02), {}),
    ("mira", "Mister Tomas? You never sell a single lamp. So how do you make any money?", "s2_mira_ask", "speak",
     (1.03, 1.08, 0.0, 0.0), {"brow": 0.3}),
    ("tomas", "Ha! The town pays me a few coins, every single week.", "s3_tomas_back", None,
     (1.0, 1.08, 0.02, -0.02), {}),
    ("tomas", "Just to keep the lights on.", "s4_mira_listen", "listen",
     (1.04, 1.1, 0.0, 0.0), {"brow": 0.8}),
    ("mira", "Every week? Even when nothing breaks?", "s5_mira_wow", "speak",
     (1.03, 1.1, 0.0, 0.0), {"brow": 0.6}),
    ("tomas", "Especially then, little one.", "s6_tomas_cu", "speak",
     (1.03, 1.08, 0.0, 0.0), {"smile": 0.4}),
    ("narrator", "And that... was the moment everything changed.", "s7_mira_smile", None,
     (1.0, 1.08, 0.0, 0.0), {}),
]

VOICE = {"narrator": ("af_heart", 0.9), "mira": ("af_bella", 1.02), "tomas": ("bm_george", 0.88)}
