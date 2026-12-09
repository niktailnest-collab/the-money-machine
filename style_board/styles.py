"""Style board: the SAME story moment in many visual styles, so the owner can compare.

Scene: a young founder at his desk late at night, laptop glowing, rain, city lights.
Each style lists how it would MOVE with free tools (the deciding factor for quality).
"""

SCENE = ("a young man in his late 20s with messy black hair and a grey hoodie sitting at a cluttered desk late "
         "at night, laptop screen glowing on his face, determined expression, rain on the window, city lights "
         "outside, coffee cup, sticky notes")

STYLES = {
    "anime_cinematic": ("Cinematic anime",
        "anime key visual, cel shaded characters, highly detailed painted anime background, dramatic cinematic "
        "lighting, glowing light rays, vivid sky colours, lens flare, masterpiece anime film still",
        "Limited animation (blinks, mouth shapes, hair and cloth), camera moves through layered paintings, "
        "rain and light effects. This is how real TV anime moves, so it suits our tools well."),
    "anime_watercolor": ("Soft watercolour anime",
        "hand-drawn anime film still, soft watercolour painted background, gentle pastel colours, clean thin "
        "line art, warm nostalgic atmosphere, slice of life anime movie",
        "Same as cinematic anime, calmer and more emotional. Very forgiving, because gentle motion is the style."),
    "storybook_paint": ("Painted storybook (current)",
        "storybook gouache painting, visible brush strokes, soft painterly shapes, warm muted colours, "
        "picture book illustration",
        "What we've tested: living paintings, LivePortrait faces, some AI motion clips."),
    "painterly_3d": ("Painterly 3D (animated-series look)",
        "stylized 3D animated series still, hand-painted textures, painterly brushstroke shading, bold "
        "rim lighting, cinematic colour grading, dramatic shadows",
        "Stills look premium. Full motion needs AI video (breaks on big actions) or real 3D models (a lot of work per person)."),
    "comic_halftone": ("Comic / Spider-Verse",
        "dynamic comic book art, bold ink outlines, halftone dot shading, offset colour printing, "
        "graphic speed lines, vibrant pop colours, dramatic angle",
        "Motion comic: panels, zooms, speed lines, text pops, low frame rate by design. Energetic and very reliable."),
    "noir_graphic": ("Graphic-novel noir",
        "graphic novel illustration, heavy black ink shadows, limited colour palette of deep blue and amber, "
        "high contrast, gritty texture, cinematic noir",
        "Motion comic with dramatic lighting changes and slow pushes. Very cinematic and serious; great for big stories."),
    "concept_art": ("Cinematic concept art",
        "cinematic digital concept art, semi-realistic painting, film still, atmospheric volumetric light, "
        "moody colour grading, matte painting background",
        "Documentary feel. Living paintings and AI motion. Faces must stay stylised so real people aren't faked."),
    "clay_stopmotion": ("Clay / stop-motion",
        "claymation stop motion film still, handmade clay characters, miniature handcrafted set, felt and "
        "cardboard props, soft studio lighting, tactile textures",
        "Stop-motion runs at 12 fps and is slightly jittery on purpose, so small AI motion glitches look natural."),
    "papercut_diorama": ("Paper-cut diorama",
        "layered paper cut art diorama, handcrafted paper layers with depth and soft shadows, warm light "
        "glowing through paper, intricate papercraft city",
        "Layers slide past each other (real parallax), and lights glow through the paper. Very reliable and beautiful."),
    "retro_80s_anime": ("Retro 80s/90s anime",
        "1990s retro anime screenshot, vintage cel animation, film grain, neon pink and cyan city lights, "
        "synthwave colours, VHS aesthetic",
        "Limited animation is authentic to the era, and grain and VHS effects hide small flaws. Strong look for an AI/tech channel."),
    "isometric_mini": ("Isometric miniature world",
        "isometric tilt-shift miniature diorama of a tiny apartment room cut away, cute detailed 3D miniature, "
        "soft lighting, toy-like, high detail",
        "Can be rebuilt in free 3D (Blender) with perfect motion. Great for 'how the business works' moments."),
    "ink_gold": ("Ink wash + gold",
        "elegant ink wash illustration, sumi-e brush strokes, minimal composition, gold leaf accents, "
        "cream paper texture, premium editorial art",
        "Slow, elegant reveals and brush strokes painting in. Calm and premium, but less suited to action."),
}
