"""Money & Machines - locked colour palette (Stage 0 draft of the style guide).

Every asset (environment, character, caption) takes its colours from here.
"""

PALETTE = {
    # core brand
    "navy":       "#1E2438",   # outlines, dark text, deep shadows
    "teal":       "#2A7F7A",
    "teal_dark":  "#1D5956",
    "teal_light": "#7FC4B8",
    "gold":       "#E8B04B",
    "gold_light": "#F5D58A",
    "coral":      "#E2694F",
    "coral_dark": "#B44D38",
    "cream":      "#F3EADB",
    "sand":       "#D9C3A0",
    # neutrals / materials
    "wood":       "#A8714A",
    "wood_dark":  "#7C5136",
    "concrete":   "#8E9AA0",
    "concrete_dk": "#6B767C",
    "brick":      "#A65A46",
    "steel":      "#5E6B78",
    "leaf":       "#4E8A5C",
    "leaf_dark":  "#2F6343",
    "plum":       "#6A4C7A",
    "sky_warm":   "#F6C98B",
    "sky_dusk":   "#C9708A",
    "sky_night":  "#2E3557",
    "white":      "#FBF8F2",
    "black":      "#14161F",
}

OUTLINE = PALETTE["navy"]

SKIN_TONES = ["#F2CBA8", "#E0AC84", "#C68B62", "#9C6644", "#6E4530"]
HAIR_COLOURS = ["#2B1E1A", "#4A3226", "#7A4B2A", "#B98A4E", "#8C8C8C", "#1E2438"]


def hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_to_linear(h):
    return tuple(srgb_to_linear(c) for c in hex_to_rgb(h))
