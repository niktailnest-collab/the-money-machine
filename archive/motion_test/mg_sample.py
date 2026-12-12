"""Style test: premium motion-graphics documentary, 100% code (SVG per frame -> cairo).
Every movement is designed (eased, springy, staggered), so nothing smears or morphs.

python mg_sample.py <out_dir> <kokoro.onnx> <voices.bin>
"""
import io
import math
import os
import random
import subprocess
import sys
import time

import cairosvg
import numpy as np
import soundfile as sf
from PIL import Image

W, H, FPS, SR = 1920, 1080, 30, 48000
C = dict(navy="#141A33", navy2="#1E2748", ink="#0E1226", teal="#2BB3A3", teal_d="#1D7F75", gold="#F4B942",
         gold_d="#D18E1E", coral="#F2705C", coral_d="#C9503F", cream="#FBF4E8", sand="#F0E2C8", sky="#9FD8E6",
         skin="#E9A97E", skin_d="#CF8A62", hair="#2A1C22", white="#FFFFFF", purple="#7A6FF0", green="#5CCB8A")

LINES = [
    "Meet Maya. Eighteen months ago, she was a freelance designer, earning two thousand dollars a month.",
    "Then she noticed something. Every single client wanted the same thing: social media posts. Hundreds of them.",
    "So she built a simple A.I. tool that writes and designs them in minutes.",
    "She charged forty-nine dollars a month.",
    "One hundred customers. Then a thousand. Then two thousand.",
    "Today, that little tool makes over one million dollars a year.",
    "Here's exactly how she did it.",
]


# ------------------------------------------------------------------ easing
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease_out(u):
    u = clamp(u)
    return 1 - (1 - u) ** 3


def ease_io(u):
    u = clamp(u)
    return 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2


def spring(u):
    """0 -> 1 with a soft overshoot."""
    u = clamp(u)
    return 1 - math.exp(-6 * u) * math.cos(9 * u)


def appear(t, start, dur=0.5):
    return clamp((t - start) / dur)


# ------------------------------------------------------------------ building blocks
DEFS = f"""<defs>
<linearGradient id="bgWarm" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{C['cream']}"/><stop offset="1" stop-color="{C['sand']}"/></linearGradient>
<linearGradient id="bgNavy" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{C['navy2']}"/><stop offset="1" stop-color="{C['ink']}"/></linearGradient>
<linearGradient id="goldG" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFD978"/><stop offset="1" stop-color="{C['gold_d']}"/></linearGradient>
<linearGradient id="area" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{C['teal']}" stop-opacity="0.55"/><stop offset="1" stop-color="{C['teal']}" stop-opacity="0"/></linearGradient>
<radialGradient id="glow"><stop offset="0" stop-color="#FFFFFF" stop-opacity="0.55"/><stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/></radialGradient>
<radialGradient id="screenGlow"><stop offset="0" stop-color="{C['sky']}" stop-opacity="0.6"/><stop offset="1" stop-color="{C['sky']}" stop-opacity="0"/></radialGradient>
<filter id="soft" x="-20%" y="-20%" width="140%" height="160%"><feGaussianBlur stdDeviation="14"/></filter>
<filter id="shadow" x="-30%" y="-30%" width="160%" height="170%"><feDropShadow dx="0" dy="14" stdDeviation="16" flood-color="#0E1226" flood-opacity="0.22"/></filter>
</defs>"""


def bg(kind, t):
    if kind == "warm":
        blobs = "".join(
            f'<circle cx="{x + 30 * math.sin(t * 0.4 + i)}" cy="{y + 20 * math.cos(t * 0.35 + i)}" r="{r}" '
            f'fill="{col}" opacity="0.18" filter="url(#soft)"/>'
            for i, (x, y, r, col) in enumerate([(260, 220, 220, C['gold']), (1680, 260, 260, C['teal']),
                                                (1500, 900, 200, C['coral']), (300, 900, 180, C['teal'])]))
        return f'<rect width="{W}" height="{H}" fill="url(#bgWarm)"/>{blobs}'
    dots = "".join(f'<circle cx="{x}" cy="{y}" r="2" fill="#FFFFFF" opacity="0.06"/>'
                   for x in range(40, W, 80) for y in range(40, H, 80))
    blobs = "".join(
        f'<circle cx="{x + 40 * math.sin(t * 0.3 + i)}" cy="{y}" r="{r}" fill="{col}" opacity="0.22" filter="url(#soft)"/>'
        for i, (x, y, r, col) in enumerate([(300, 200, 280, C['purple']), (1650, 850, 320, C['teal'])]))
    return f'<rect width="{W}" height="{H}" fill="url(#bgNavy)"/>{dots}{blobs}'


def text(x, y, s, size, fill, weight=700, anchor="middle", opacity=1.0, extra=""):
    s = s.replace("&", "&amp;")
    return (f'<text x="{x}" y="{y}" font-family="Poppins" font-weight="{weight}" font-size="{size}" '
            f'fill="{fill}" text-anchor="{anchor}" opacity="{opacity:.3f}" {extra}>{s}</text>')


def card(x, y, w, h, fill, r=28, extra=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" filter="url(#shadow)" {extra}/>'


def maya(x, y, s, t, mood="happy", arms="desk", look=0.0, talk=False):
    """Flat, rounded character (no outlines, soft shading). (x, y) = bottom centre of torso."""
    blink = 1.0
    for bt in (1.2, 4.1, 6.9, 9.6, 12.8, 15.5, 18.9, 22.3, 25.6, 28.4):
        if 0 <= t - bt < 0.14:
            blink = abs(1 - 2 * (t - bt) / 0.14) * 0.9 + 0.1
    bob = 3 * math.sin(t * 2.2)
    tilt = 2.5 * math.sin(t * 1.1) + (3 if mood == "wow" else 0)
    hx, hy = 0, -330 + bob
    # mouth by mood
    if mood == "wow":
        mouth = f'<ellipse cx="{look * 8}" cy="46" rx="12" ry="15" fill="{C["ink"]}"/>'
    elif mood == "joy":
        mouth = (f'<path d="M{-26 + look * 8},36 Q{look * 8},74 {26 + look * 8},36 Z" fill="{C["ink"]}"/>'
                 f'<path d="M{-14 + look * 8},55 Q{look * 8},66 {14 + look * 8},55" fill="{C["coral"]}"/>')
    elif mood == "think":
        mouth = f'<path d="M{-14 + look * 8},46 Q{look * 8},40 {16 + look * 8},44" stroke="{C["ink"]}" stroke-width="6" fill="none" stroke-linecap="round"/>'
    else:
        o = 6 + 8 * abs(math.sin(t * 13)) if talk else 0
        mouth = (f'<path d="M{-20 + look * 8},40 Q{look * 8},{58 + o} {20 + look * 8},40" stroke="{C["ink"]}" '
                 f'stroke-width="6" fill="{C["ink"] if o else "none"}" stroke-linecap="round"/>')
    brow_y = -38 if mood == "wow" else -28
    eyes = "".join(
        f'<g transform="translate({ex + look * 10},0) scale(1,{blink:.2f})">'
        f'<ellipse cx="0" cy="0" rx="11" ry="15" fill="{C["ink"]}"/><circle cx="-4" cy="-5" r="4" fill="#FFF"/></g>'
        f'<path d="M{ex - 16 + look * 10},{brow_y} Q{ex + look * 10},{brow_y - 10} {ex + 16 + look * 10},{brow_y}" '
        f'stroke="{C["hair"]}" stroke-width="7" fill="none" stroke-linecap="round"/>'
        for ex in (-38, 38))
    head = (f'<g transform="translate({hx},{hy}) rotate({tilt:.2f})">'
            f'<circle cx="0" cy="-118" r="54" fill="{C["hair"]}"/>'                      # bun
            f'<circle cx="0" cy="0" r="112" fill="{C["hair"]}"/>'                         # hair back
            f'<ellipse cx="0" cy="14" rx="96" ry="104" fill="{C["skin"]}"/>'
            f'<path d="M30,-80 Q110,-10 70,110 Q96,40 96,14 Q96,-60 30,-80 Z" fill="{C["skin_d"]}" opacity="0.45"/>'
            f'<path d="M-100,-10 Q-92,-104 0,-108 Q92,-104 102,-10 Q70,-60 10,-62 Q-50,-60 -100,-10 Z" fill="{C["hair"]}"/>'
            f'<ellipse cx="{-58 + look * 8}" cy="30" rx="18" ry="10" fill="{C["coral"]}" opacity="0.35"/>'
            f'<ellipse cx="{58 + look * 8}" cy="30" rx="18" ry="10" fill="{C["coral"]}" opacity="0.35"/>'
            f'{eyes}<path d="M{look * 9 - 4},10 Q{look * 9 + 6},22 {look * 9 - 6},24" stroke="{C["skin_d"]}" stroke-width="5" fill="none" stroke-linecap="round"/>'
            f'{mouth}</g>')
    neck = f'<rect x="-24" y="{-240 + bob}" width="48" height="50" rx="20" fill="{C["skin_d"]}"/>'
    torso = (f'<path d="M-130,0 Q-140,-170 -70,-205 Q0,-225 70,-205 Q140,-170 130,0 Z" fill="{C["teal"]}"/>'
             f'<path d="M40,-210 Q130,-170 130,0 L60,0 Q80,-120 40,-210 Z" fill="{C["teal_d"]}" opacity="0.6"/>'
             f'<path d="M-40,-212 Q0,-180 40,-212" stroke="{C["teal_d"]}" stroke-width="10" fill="none" stroke-linecap="round"/>')
    if arms == "up":
        wave = 12 * math.sin(t * 9)
        arm = "".join(
            f'<g transform="translate({sx * 110},-170) rotate({sx * (-150 + wave)})">'
            f'<rect x="-22" y="0" width="44" height="150" rx="22" fill="{C["teal"]}"/>'
            f'<circle cx="0" cy="160" r="26" fill="{C["skin"]}"/></g>' for sx in (-1, 1))
    else:  # resting on the desk / typing
        tap = 6 * math.sin(t * 16) if arms == "type" else 0
        arm = "".join(
            f'<g transform="translate({sx * 105},-160) rotate({sx * 28})">'
            f'<rect x="-22" y="0" width="44" height="140" rx="22" fill="{C["teal"]}"/></g>'
            f'<circle cx="{sx * 70}" cy="{-28 + (tap if sx > 0 else -tap)}" r="26" fill="{C["skin"]}"/>'
            for sx in (-1, 1))
    return (f'<g transform="translate({x},{y}) scale({s})">'
            f'<ellipse cx="0" cy="8" rx="170" ry="22" fill="{C["ink"]}" opacity="0.12"/>'
            f'{torso}{neck}{head}{arm}</g>')


def desk_laptop(x, y, s, t, screen_on=True):
    glow = f'<ellipse cx="0" cy="-120" rx="260" ry="160" fill="url(#screenGlow)" opacity="{0.5 + 0.1 * math.sin(t * 3):.2f}"/>' if screen_on else ""
    return (f'<g transform="translate({x},{y}) scale({s})">{glow}'
            f'<rect x="-420" y="0" width="840" height="40" rx="20" fill="{C["coral_d"]}"/>'
            f'<rect x="-420" y="-8" width="840" height="30" rx="15" fill="{C["coral"]}"/>'
            f'<path d="M-170,-10 L-150,-200 L150,-200 L170,-10 Z" fill="#3B4466"/>'
            f'<path d="M-140,-30 L-124,-184 L124,-184 L140,-30 Z" fill="{C["sky"]}" opacity="0.9"/>'
            f'<rect x="-200" y="-14" width="400" height="16" rx="8" fill="#55608A"/>'
            f'<circle cx="0" cy="-110" r="18" fill="#FFFFFF" opacity="0.8"/>'
            f'<rect x="290" y="-70" width="56" height="62" rx="12" fill="{C["white"]}"/>'
            f'<path d="M346,-56 q26,6 0,28" stroke="{C["white"]}" stroke-width="10" fill="none"/>'
            + "".join(f'<path d="M{300 + k * 14},-80 q-10,-20 0,-40" stroke="#FFFFFF" stroke-width="4" fill="none" opacity="{0.4 + 0.3 * math.sin(t * 2 + k):.2f}"/>' for k in range(3)) +
            '</g>')


def post_card(x, y, s, hue, k):
    cols = [C["coral"], C["teal"], C["gold"], C["purple"], C["green"]]
    a, b = cols[k % 5], cols[(k + 2) % 5]
    return (f'<g transform="translate({x},{y}) scale({s})">'
            f'<rect x="-60" y="-75" width="120" height="150" rx="16" fill="#FFFFFF" filter="url(#shadow)"/>'
            f'<rect x="-48" y="-62" width="96" height="76" rx="10" fill="{a}"/>'
            f'<circle cx="-20" cy="-30" r="16" fill="{b}"/>'
            f'<rect x="-48" y="26" width="80" height="10" rx="5" fill="#D9DDE8"/>'
            f'<rect x="-48" y="44" width="56" height="10" rx="5" fill="#D9DDE8"/>'
            f'<path d="M30,52 l8,-8 l8,8" stroke="{C["coral"]}" stroke-width="5" fill="none"/></g>')


def coin(x, y, r, rot=0):
    return (f'<g transform="translate({x},{y}) rotate({rot})"><circle r="{r}" fill="url(#goldG)"/>'
            f'<circle r="{r * 0.74}" fill="none" stroke="#FFE7A3" stroke-width="{r * 0.08}"/>'
            f'{text(0, r * 0.32, "$", r * 0.9, C["gold_d"])}</g>')


def money(v):
    return f"${v:,.0f}"


# ------------------------------------------------------------------ scenes
def scene(i, t, lt, dur):
    """t = global time, lt = time since this scene started, dur = scene length."""
    out = []
    if i == 0:
        out.append(bg("warm", t))
        cam = 1.0 + 0.04 * ease_io(lt / dur)
        out.append(f'<g transform="translate(960,540) scale({cam}) translate(-960,-540)">')
        sp = spring(lt / 0.9)
        out.append(f'<g transform="translate(600,860) scale({sp:.3f}) translate(-600,-860)">'
                   f'{maya(600, 800, 1.0, t, "happy", "type", 0.3)}{desk_laptop(600, 930, 0.8, t)}</g>')
        a = appear(lt, 0.8, 0.6)
        out.append(f'<g opacity="{a:.2f}" transform="translate({60 * (1 - ease_out(a))},0)">')
        out.append(card(1080, 300, 640, 420, C["white"]))
        out.append(text(1400, 380, "FREELANCE DESIGNER", 34, C["teal_d"], 700))
        v = 2000 * ease_out((lt - 1.4) / 2.2)
        out.append(text(1400, 520, money(v), 120, C["navy"], 700))
        out.append(text(1400, 590, "per month", 40, "#7A8199", 500))
        out.append(f'<rect x="1160" y="640" width="{480 * ease_out((lt - 1.4) / 2.2):.0f}" height="14" rx="7" fill="{C["gold"]}"/>')
        out.append("</g></g>")
    elif i == 1:
        out.append(bg("navy", t))
        out.append(maya(960, 1000, 0.8, t, "wow" if lt > 2.2 else "think", "desk", 0.0))
        rnd = random.Random(4)
        n = 0
        for row in range(3):
            for col in range(8):
                x = 180 + col * 225 + (row % 2) * 40
                y = 170 + row * 215
                if 700 < x < 1220 and row > 0:
                    continue
                st = 0.5 + n * 0.12
                s = spring((lt - st) / 0.6)
                if s > 0.001:
                    rot = rnd.uniform(-8, 8)
                    out.append(f'<g transform="rotate({rot:.1f} {x} {y})">{post_card(x, y, s, 0, n)}</g>')
                n += 1
        a = appear(lt, 3.2, 0.5)
        out.append(card(560, 940, 800, 110, C["coral"], 55, f'opacity="{a:.2f}"'))
        out.append(text(960, 1012, "SAME REQUEST. EVERY CLIENT.", 48, C["white"], 700, opacity=a))
    elif i == 2:
        out.append(bg("navy", t))
        z = 1 + 0.06 * ease_io(lt / dur)
        out.append(f'<g transform="translate(960,560) scale({z}) translate(-960,-560)">')
        out.append(card(260, 150, 1400, 800, "#F7F8FC", 34))
        out.append(f'<rect x="260" y="150" width="300" height="800" rx="34" fill="#EEF0F7"/>')
        out.append(text(410, 240, "PostPilot", 40, C["navy"], 700))
        for k, lab in enumerate(["Create", "Library", "Schedule", "Brands"]):
            out.append(f'<rect x="300" y="{300 + k * 80}" width="220" height="56" rx="16" fill="{C["teal"] if k == 0 else "#FFFFFF"}"/>')
            out.append(text(410, 338 + k * 80, lab, 28, C["white"] if k == 0 else C["navy"], 600))
        prompt = "30 posts for a cosy coffee shop"
        nchar = int(len(prompt) * clamp((lt - 0.4) / 1.6))
        out.append(f'<rect x="610" y="200" width="1000" height="90" rx="20" fill="#FFFFFF" stroke="#D9DDE8" stroke-width="3"/>')
        cursor = "|" if int(t * 3) % 2 == 0 else ""
        out.append(text(640, 258, prompt[:nchar] + cursor, 34, C["navy"], 500, "start"))
        bpress = spring((lt - 2.1) / 0.4)
        out.append(f'<g transform="translate(1520,245) scale({0.9 + 0.1 * bpress:.2f})"><rect x="-70" y="-34" width="140" height="68" rx="20" fill="{C["coral"]}"/>'
                   f'{text(-10, 12, "Make", 30, C["white"], 700)}'
                   f'<path d="M40,-12 l5,10 l10,5 l-10,5 l-5,10 l-5,-10 l-10,-5 l10,-5 Z" fill="{C["gold"]}"/></g>')
        for k in range(10):
            col, row = k % 5, k // 5
            x, y = 720 + col * 190, 450 + row * 240
            s = spring((lt - 2.5 - k * 0.12) / 0.5)
            if s > 0.001:
                out.append(post_card(x, y, s * 1.15, 0, k))
        if lt > 2.3:
            for k in range(14):
                ang = k / 14 * math.tau + t
                rr = 260 + 120 * ease_out((lt - 2.3) / 1.0)
                a = clamp(1 - (lt - 2.3) / 1.2)
                out.append(f'<circle cx="{1520 + math.cos(ang) * rr * 0.4:.0f}" cy="{245 + math.sin(ang) * rr * 0.4:.0f}" r="6" fill="{C["gold"]}" opacity="{a:.2f}"/>')
        out.append("</g>")
    elif i == 3:
        out.append(bg("warm", t))
        for k in range(6):
            a = appear(lt, 0.6 + k * 0.1, 0.4)
            y = 980 - 520 * ease_out((lt - 0.6 - k * 0.1) / 1.4) + 30 * math.sin(t * 2 + k)
            out.append(f'<g opacity="{a:.2f}">{coin(300 + k * 270, y, 46, 20 * math.sin(t * 3 + k))}</g>')
        sw = spring((lt - 0.1) / 1.1)
        rot = 18 * (1 - sw) + 3 * math.sin(t * 2.4) * clamp(lt - 1)
        out.append(f'<g transform="translate(960,520) rotate({rot:.2f}) scale({0.5 + 0.5 * sw:.3f})">'
                   f'<path d="M-330,-150 L230,-150 L360,0 L230,150 L-330,150 Q-360,150 -360,120 L-360,-120 Q-360,-150 -330,-150 Z" '
                   f'fill="{C["coral"]}" filter="url(#shadow)"/><circle cx="250" cy="0" r="26" fill="{C["cream"]}"/>'
                   f'{text(-60, 40, "$49", 170, C["white"], 700)}{text(-60, 110, "PER MONTH", 36, C["cream"], 600)}</g>')
    elif i == 4:
        out.append(bg("navy", t))
        x0, y0, x1, y1 = 820, 900, 1700, 220
        for k in range(5):
            yy = y0 - k * (y0 - y1) / 4
            out.append(f'<line x1="{x0}" y1="{yy}" x2="{x1}" y2="{yy}" stroke="#FFFFFF" stroke-opacity="0.08" stroke-width="2"/>')
        pts = [(0, 0.0), (0.2, 0.03), (0.35, 0.05), (0.5, 0.12), (0.62, 0.3), (0.75, 0.48), (0.88, 0.75), (1.0, 1.0)]
        prog = ease_io(clamp((lt - 0.3) / (dur - 0.8)))
        vis = [(x0 + px * (x1 - x0), y0 - py * (y0 - y1)) for px, py in pts if px <= prog]
        if len(vis) >= 1:
            lastpx = prog
            idx = max(j for j, (px, _) in enumerate(pts) if px <= prog)
            if idx + 1 < len(pts):
                (pa, ya), (pb, yb) = pts[idx], pts[idx + 1]
                f = (prog - pa) / (pb - pa)
                vis.append((x0 + prog * (x1 - x0), y0 - (ya + (yb - ya) * f) * (y0 - y1)))
            d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in vis)
            area = d + f" L{vis[-1][0]:.1f},{y0} L{x0},{y0} Z"
            out.append(f'<path d="{area}" fill="url(#area)"/>')
            out.append(f'<path d="{d}" stroke="{C["teal"]}" stroke-width="10" fill="none" stroke-linecap="round" stroke-linejoin="round"/>')
            hx, hy = vis[-1]
            out.append(f'<circle cx="{hx}" cy="{hy}" r="30" fill="url(#glow)"/><circle cx="{hx}" cy="{hy}" r="14" fill="{C["gold"]}"/>')
        users = 2000 * (0.0 if prog < 0.05 else min(1.0, (prog ** 2.2)))
        out.append(card(300, 140, 560, 200, C["white"]))
        out.append(text(580, 230, f"{users:,.0f}", 96, C["navy"], 700))
        out.append(text(580, 300, "paying customers", 34, "#7A8199", 500))
        for k, (lab, at) in enumerate([("100", 0.15), ("1,000", 0.45), ("2,000", 0.85)]):
            a = appear(lt, 0.3 + at * (dur - 0.8), 0.3)
            out.append(f'<g opacity="{a:.2f}" transform="translate(0,{(1 - ease_out(a)) * 20:.1f})">'
                       f'{card(330, 390 + k * 120, 400, 90, C["coral"] if k == 2 else C["navy2"], 45)}'
                       f'{text(530, 450 + k * 120, lab + " customers", 36, C["white"], 700)}</g>')
    elif i == 5:
        out.append(bg("navy", t))
        rnd = random.Random(9)
        for k in range(90):
            x = rnd.uniform(0, W)
            sp = rnd.uniform(200, 420)
            y = -50 + (lt - rnd.uniform(0, 0.6)) * sp
            if 0 < y < H + 40:
                col = rnd.choice([C["gold"], C["coral"], C["teal"], C["white"], C["purple"]])
                r = rnd.uniform(-180, 180) + lt * rnd.uniform(-200, 200)
                out.append(f'<rect x="{x + 30 * math.sin(lt * 3 + k):.0f}" y="{y:.0f}" width="16" height="9" fill="{col}" transform="rotate({r:.0f} {x:.0f} {y:.0f})"/>')
        out.append(maya(420, 1100, 0.85, t, "joy", "up"))
        s = spring((lt - 0.2) / 0.8)
        v = 1_176_000 * ease_out((lt - 0.3) / 2.4)
        out.append(f'<g transform="translate(1180,470) scale({s:.3f})">'
                   f'<ellipse cx="0" cy="-30" rx="520" ry="220" fill="url(#glow)" opacity="0.5"/>'
                   f'{text(0, 20, money(v), 150, "url(#goldG)", 700)}{text(0, 100, "PER YEAR", 48, C["cream"], 600)}</g>')
        for k in range(4):
            a = appear(lt, 1.0 + k * 0.15, 0.3)
            out.append(f'<g opacity="{a:.2f}">{coin(900 + k * 160, 820 + 20 * math.sin(t * 3 + k), 40, 15 * math.sin(t * 4 + k))}</g>')
    else:
        out.append(bg("navy", t))
        s = spring(lt / 0.9)
        gear = "".join(f'<rect x="-14" y="-118" width="28" height="40" rx="6" fill="{C["teal"]}" transform="rotate({k * 45 + t * 30:.1f})"/>' for k in range(8))
        out.append(f'<g transform="translate(960,420) scale({s:.3f})"><g>{gear}<circle r="92" fill="{C["teal"]}"/></g>'
                   f'{coin(0, 0, 62)}</g>')
        a = appear(lt, 0.5, 0.5)
        out.append(text(960, 640, "MONEY & MACHINES", 84, C["white"], 700, opacity=a))
        b = appear(lt, 1.0, 0.5)
        out.append(text(960, 720, "Here's exactly how she did it.", 44, C["gold"], 500, opacity=b))
    return "".join(out)


def frame_svg(t, starts, total):
    k = max(j for j, s in enumerate(starts) if s <= t or j == 0)
    st = starts[k]
    en = starts[k + 1] if k + 1 < len(starts) else total
    body = scene(k, t, t - st, en - st)
    # circle-wipe transition into the next scene
    trans = ""
    if k + 1 < len(starts) and t > en - 0.45:
        u = ease_io((t - (en - 0.45)) / 0.45)
        nxt = scene(k + 1, t, 0.0, 1.0)
        trans = (f'<defs><clipPath id="wipe"><circle cx="960" cy="540" r="{u * 1150:.0f}"/></clipPath></defs>'
                 f'<circle cx="960" cy="540" r="{u * 1160 + 14:.0f}" fill="{C["gold"]}"/>'
                 f'<g clip-path="url(#wipe)">{nxt}</g>')
    fade = clamp(min(t / 0.5, (total - t) / 0.7))
    cover = f'<rect width="{W}" height="{H}" fill="{C["ink"]}" opacity="{1 - fade:.3f}"/>' if fade < 1 else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
            f'{DEFS}{body}{trans}{cover}</svg>')


# ------------------------------------------------------------------ sound
def blip(f0=880, dur=0.09, vol=0.25):
    n = int(dur * SR)
    tt = np.arange(n) / SR
    return (np.sin(2 * np.pi * f0 * tt * (1 + 0.6 * tt / dur)) * np.exp(-tt * 40) * vol).astype(np.float32)


def chime(vol=0.35):
    n = int(1.4 * SR)
    tt = np.arange(n) / SR
    s = sum(np.sin(2 * np.pi * f * tt) * np.exp(-tt * d) for f, d in ((1046, 3), (1318, 3.5), (1568, 4), (2093, 5)))
    return (s / 4 * vol).astype(np.float32)


def main(out_dir, model, voices):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "stage0"))
    import audio_mix
    from kokoro_onnx import Kokoro
    os.makedirs(out_dir, exist_ok=True)
    t0 = time.time()
    k = Kokoro(model, voices)
    clips = []
    for ln in LINES:
        a, sr = k.create(ln, voice="af_heart", speed=0.98, lang="en-us")
        a = np.asarray(a, np.float32)
        idx = np.where(np.abs(a) > 0.01)[0]
        a = a[max(0, idx[0] - 400): idx[-1] + 1600]
        clips.append(np.interp(np.arange(len(a) * 2) / 2, np.arange(len(a)), a).astype(np.float32))
    starts, t = [], 0.0
    vstarts = []
    for a in clips:
        starts.append(t)
        vstarts.append(t + 0.45)
        t += len(a) / SR + 0.75
    total = t + 1.2
    silent = os.path.join(out_dir, "silent.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
                           "-crf", "16", "-pix_fmt", "yuv420p", silent], stdin=subprocess.PIPE)
    n = int(total * FPS)
    rng = np.random.default_rng(1)
    grain = [rng.normal(0, 2.2, (H, W, 1)).astype(np.float32) for _ in range(4)]
    for i in range(n):
        tt = i / FPS
        png = cairosvg.svg2png(bytestring=frame_svg(tt, starts, total).encode(), output_width=W, output_height=H)
        a = np.asarray(Image.open(io.BytesIO(png)).convert("RGB")).astype(np.float32)
        a = np.clip(a + grain[i % 4], 0, 255).astype(np.uint8)
        ff.stdin.write(a.tobytes())
        if i % (FPS * 5) == 0:
            Image.fromarray(a).save(os.path.join(out_dir, f"preview_{i:05d}.jpg"), quality=90)
            print(f"[mg] {tt:.1f}/{total:.1f}s", flush=True)
    ff.stdin.close()
    ff.wait()
    N = int(total * SR)
    mix = np.zeros((N, 2), np.float32)
    duck = np.full(N, 0.32, np.float32)
    for s, a in zip(vstarts, clips):
        i0 = int(s * SR)
        e = min(N, i0 + len(a))
        mix[i0:e] += a[: e - i0, None]
        duck[max(0, i0 - SR // 5): min(N, e + SR // 4)] = 0.15
    duck = np.convolve(duck, np.ones(SR // 4) / (SR // 4), mode="same")
    mix += audio_mix.music(total + 1)[:N] * duck[:, None]

    def put(snd, at, g=1.0):
        i0 = int(at * SR)
        e = min(N, i0 + len(snd))
        if e > i0:
            mix[i0:e] += snd[: e - i0, None] * g

    for s in starts[1:]:
        put(audio_mix.whoosh(0.5), s - 0.5, 0.16)
    put(blip(660), starts[0] + 0.1)                       # Maya pops in
    for k_ in range(20):
        put(blip(700 + 40 * (k_ % 5), 0.06, 0.12), starts[1] + 0.5 + k_ * 0.12)  # cards popping
    put(blip(990, 0.12, 0.3), starts[2] + 2.1)            # button press
    put(chime(0.25), starts[3] + 0.3)                      # price tag
    put(chime(0.4), starts[5] + 0.3)                       # the big number
    mix = np.clip(mix, -0.98, 0.98)
    wav = os.path.join(out_dir, "mix.wav")
    sf.write(wav, mix, SR)
    final = os.path.join(out_dir, "motion_graphics_sample.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav, "-af",
                    "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", final], check=True)
    os.remove(silent)
    print(f"[mg] done {final} ({total:.1f}s video, {time.time() - t0:.0f}s to make)")


if __name__ == "__main__":
    main(*sys.argv[1:4])
