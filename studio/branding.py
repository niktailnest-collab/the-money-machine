"""The channel's picture and banner, drawn in the films' own style (flat colours, thick dark outlines, gold accent).

    python studio/branding.py <out dir> [background set picture]
        -> channel_picture.png (800x800, reads as a circle) and channel_banner.png (2560x1440; the text stays inside
           YouTube's 1546x423 safe area, so it shows on phones, computers and TVs)
"""
import math
import os
import sys

import cairocffi as cairo

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from engine import puppet as P  # noqa: E402

NAVY = (0.07, 0.10, 0.20)
GOLD = (0.99, 0.72, 0.16)
TEAL = (0.16, 0.72, 0.70)
INK = (0.08, 0.06, 0.10)
FONT = "Poppins"


def text(ctx, s, x, y, size, col, align="center", stroke=0.0):
    ctx.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(size)
    xb, yb, w, h, xa, ya = ctx.text_extents(s)
    x0 = x - (w / 2 + xb if align == "center" else 0)
    ctx.move_to(x0, y)
    ctx.text_path(s)
    if stroke:
        ctx.set_source_rgb(*INK)
        ctx.set_line_width(stroke)
        ctx.set_line_join(1)
        ctx.stroke_preserve()
    ctx.set_source_rgb(*col)
    ctx.fill()
    return w


def coin_gear(ctx, cx, cy, r, teeth=12):
    """A gold coin whose rim is a gear: money and machines in one shape."""
    ctx.save()
    ctx.translate(cx, cy)
    ctx.new_path()
    for i in range(teeth * 2):
        a0 = i * math.pi / teeth
        rr = r if i % 2 == 0 else r * 0.88
        ctx.arc(0, 0, rr, a0, a0 + math.pi / teeth)
    ctx.close_path()
    ctx.set_source_rgb(*INK)
    ctx.set_line_width(r * 0.10)
    ctx.set_line_join(1)
    ctx.stroke_preserve()
    ctx.set_source_rgb(*GOLD)
    ctx.fill()
    ctx.arc(0, 0, r * 0.72, 0, 2 * math.pi)
    ctx.set_source_rgb(0.96, 0.60, 0.10)
    ctx.fill_preserve()
    ctx.set_source_rgb(*INK)
    ctx.set_line_width(r * 0.05)
    ctx.stroke()
    ctx.arc(0, 0, r * 0.62, math.pi * 1.1, math.pi * 1.55)  # a shine
    ctx.set_source_rgba(1, 1, 1, 0.55)
    ctx.set_line_width(r * 0.06)
    ctx.set_line_cap(1)
    ctx.stroke()
    ctx.restore()


def picture(out):
    S = 800
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, S, S)
    ctx = cairo.Context(surf)
    g = cairo.RadialGradient(S * 0.5, S * 0.42, 40, S * 0.5, S * 0.5, S * 0.62)
    g.add_color_stop_rgb(0, 0.13, 0.20, 0.38)
    g.add_color_stop_rgb(1, *NAVY)
    ctx.set_source(g)
    ctx.paint()
    coin_gear(ctx, S / 2, S * 0.47, S * 0.33)
    text(ctx, "M&M", S / 2, S * 0.53, S * 0.20, (1, 1, 1), stroke=S * 0.022)
    # a small spark of teal: the "machines" accent
    ctx.arc(S * 0.74, S * 0.24, S * 0.035, 0, 2 * math.pi)
    ctx.set_source_rgb(*TEAL)
    ctx.fill()
    surf.write_to_png(os.path.join(out, "channel_picture.png"))


def banner(out, bg=None):
    W, H = 2560, 1440
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_source_rgb(*NAVY)
    ctx.paint()
    if bg and os.path.exists(bg):  # one of the films' own painted sets, darkened so the words read
        img = cairo.ImageSurface.create_from_png(bg)
        k = max(W / img.get_width(), H / img.get_height())
        ctx.save()
        ctx.scale(k, k)
        ctx.set_source_surface(img, (W / k - img.get_width()) / 2, (H / k - img.get_height()) / 2)
        ctx.paint()
        ctx.restore()
        ctx.set_source_rgba(*NAVY, 0.62)
        ctx.paint()
    # the middle band (what phones and computers show) gets a soft dark strip behind the words
    g = cairo.LinearGradient(0, H / 2 - 260, 0, H / 2 + 260)
    g.add_color_stop_rgba(0, *NAVY, 0)
    g.add_color_stop_rgba(0.5, *NAVY, 0.75)
    g.add_color_stop_rgba(1, *NAVY, 0)
    ctx.rectangle(0, H / 2 - 260, W, 520)
    ctx.set_source(g)
    ctx.fill()
    # safe area: 1546 x 423, centred
    sx, sy = (W - 1546) / 2, (H - 423) / 2
    coin_gear(ctx, sx + 150, H / 2, 135)
    text(ctx, "M&M", sx + 150, H / 2 + 30, 82, (1, 1, 1), stroke=9)
    tx = sx + 330
    text(ctx, "MONEY & MACHINES", tx, sy + 175, 112, (1, 1, 1), align="left", stroke=10)
    text(ctx, "Real people. Real numbers. How they built it with AI.", tx, sy + 258, 44, GOLD, align="left")
    # a pill: the promise
    ctx.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(40)
    w = ctx.text_extents("NEW STORY EVERY WEEK")[2]
    P._rrect(ctx, tx, sy + 300, w + 60, 70, 35)
    ctx.set_source_rgb(*TEAL)
    ctx.fill()
    text(ctx, "NEW STORY EVERY WEEK", tx + 30, sy + 348, 40, INK, align="left")
    # two original drawn characters at the sides of the band (nobody real)
    for x, face, d in ((sx - 190, 1, P.Design(hair="curly", hair_color=(0.45, 0.22, 0.1), top="hoodie",
                                                 top_color=(0.88, 0.47, 0.2), skin=(0.72, 0.52, 0.37))),
                       (sx + 1546 + 190, -1, P.Design(hair="ponytail", hair_color=(0.15, 0.1, 0.25), top="blazer",
                                                      top_color=(0.2, 0.3, 0.45), feminine=True, width=0.9,
                                                      skin=(0.95, 0.80, 0.66)))):
        st = P.State(pose=dict(P.POSES["celebrate" if face == 1 else "point"]), emotion="excited" if face == 1
                     else "happy", facing=face, legs=True, mouth="C")
        P._ellipse(ctx, x, 1150, 120, 18)  # standing on the room's floor (feet below the phone/computer band)
        ctx.set_source_rgba(0, 0, 0, 0.35)
        ctx.fill()
        P.draw(ctx, d, x, 1150 - 470 * 1.05, 1.05, 0, st)
    surf.write_to_png(os.path.join(out, "channel_banner.png"))


if __name__ == "__main__":
    os.makedirs(sys.argv[1], exist_ok=True)
    picture(sys.argv[1])
    banner(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
