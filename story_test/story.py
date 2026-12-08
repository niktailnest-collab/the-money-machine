"""'The Lantern Maker' - a short original story test in a painted storybook style.

Each shot: the painting prompt, narration, camera move and living effects.
"""

STYLE = ("painterly digital illustration, gouache and oil brush strokes, storybook animation film still, "
         "soft painted textures, warm cinematic rim light, rich atmosphere, expressive emotional face, "
         "detailed hand-painted background, muted earthy palette with glowing warm accents, masterpiece")
NEGATIVE = ("photo, photorealistic, 3d render, cgi, plastic, text, letters, watermark, signature, logo, "
            "blurry, deformed, extra fingers, bad hands, bad anatomy, ugly, lowres, jpeg artifacts, frame, border")

MIRA = ("a young girl of about twelve with two long black braids, warm tan skin, big dark brown eyes, "
        "wearing a beige wool coat with a fur collar and a red scarf")

# camera: (zoom_from, zoom_to, pan_x_from, pan_x_to, pan_y_from, pan_y_to)  pan in fraction of width/height
# fx: rain | embers | dust | snow | glow | flicker
SHOTS = [
    dict(id="s01_town",
         prompt="wide establishing shot of an old narrow town street at night in heavy rain, wooden houses, "
                "dozens of glowing paper lanterns, wet cobblestones reflecting warm light, misty blue sky",
         text="In a little town where it rained every single night... everyone needed light.",
         cam=(1.0, 1.12, 0.0, 0.0, 0.03, -0.02), fx=["rain", "flicker", "glow"], dur=6.0),
    dict(id="s02_workshop",
         prompt=f"{MIRA} sitting at a cluttered wooden workbench painting a paper lantern by candlelight, "
                "cozy small workshop full of hanging paper lanterns, warm orange glow, focused gentle smile",
         text="Mira made the most beautiful paper lanterns on the whole street.",
         cam=(1.08, 1.0, -0.03, 0.03, 0.0, 0.0), fx=["dust", "flicker", "glow"], dur=5.5),
    dict(id="s03_stall",
         prompt=f"{MIRA} standing behind a small market stall of glowing lanterns in the rain at night, "
                "the street almost empty, people with umbrellas walking past without stopping, lonely mood",
         text="But a good lantern lasts for years. Once people bought one... they never came back.",
         cam=(1.0, 1.1, 0.04, -0.02, 0.0, -0.02), fx=["rain", "flicker"], dur=6.5),
    dict(id="s04_jar",
         prompt=f"close-up of {MIRA} looking sadly into an almost empty glass jar with three copper coins, "
                "tears in her eyes, sitting by a small candle, dark cold room, blue moonlight from a window",
         text="By winter, her coin jar was almost empty.",
         cam=(1.05, 1.2, 0.0, 0.0, 0.0, -0.03), fx=["dust", "flicker"], dur=5.0),
    dict(id="s05_lamplighter",
         prompt=f"{MIRA} watching through a rainy window as an old lamplighter with a long pole lights a "
                "street lamp outside at dusk, his face glowing, she looks curious and surprised",
         text="Then one evening, she watched the old lamplighter make his rounds... and an idea sparked.",
         cam=(1.15, 1.0, 0.02, -0.02, 0.0, 0.0), fx=["rain", "embers", "glow"], dur=6.5),
    dict(id="s06_idea",
         prompt=f"{MIRA} smiling with excitement, holding up a glowing lantern in a dark workshop, "
                "warm light on her face, sparks and floating embers around her, determined hopeful eyes",
         text="What if people didn't buy a lantern... but paid her a coin each week, to bring them light?",
         cam=(1.0, 1.18, 0.0, 0.0, 0.0, -0.02), fx=["embers", "flicker", "glow"], dur=6.5),
    dict(id="s07_rounds",
         prompt=f"{MIRA} walking down a rainy town street at dusk carrying a pole with a flame, lighting "
                "paper lanterns hanging over many doorways, neighbours waving from windows, magical warm glow",
         text="So every evening, rain or snow, she lit every lantern on the street.",
         cam=(1.0, 1.1, -0.05, 0.05, 0.0, 0.0), fx=["rain", "flicker", "glow"], dur=6.0),
    dict(id="s08_full_jar",
         prompt=f"{MIRA} laughing happily at her workbench, a big glass jar overflowing with copper coins, "
                "warm cozy workshop full of glowing lanterns, golden light, joyful mood",
         text="Her customers never left. And every week, the coins kept coming.",
         cam=(1.1, 1.0, 0.0, 0.0, -0.02, 0.0), fx=["dust", "flicker", "glow"], dur=5.5),
    dict(id="s09_end",
         prompt="the whole old town at night seen from a hill, every window and lantern glowing warm "
                "through soft rain, a small girl with braids standing on the hill looking at it, peaceful",
         text="Today... we call Mira's idea a subscription.",
         cam=(1.15, 1.0, 0.0, 0.0, 0.0, 0.03), fx=["rain", "glow"], dur=6.5),
]
