"""Recipe looks and sounds for the cutter: colour palettes, music styles, date stamps, progress counter, chat bubbles.

Everything here is chosen per video by the storyboard's "recipe" (studio/formats.json), so videos look and sound
different from each other while staying in the locked anime-stills format.
"""
import re

import numpy as np
from PIL import ImageDraw

# ---------------------------------------------------------------- colour palettes (applied to float frames 0..1)
PALETTES = {  # channel gains (r, g, b), saturation, contrast, black lift, shadow tint (r, g, b)
    "golden_hour": ((1.08, 1.0, 0.86), 1.08, 1.0, 0.0, (0.03, 0.01, -0.02)),
    "neon_night": ((0.86, 0.95, 1.16), 1.22, 1.1, 0.0, (-0.02, 0.0, 0.06)),
    "pastel_day": ((1.03, 1.02, 1.04), 0.72, 0.86, 0.08, (0.02, 0.01, 0.03)),
    "muted_film": ((1.03, 1.0, 0.95), 0.58, 0.88, 0.06, (0.0, 0.015, 0.02)),
    "high_contrast": ((1.0, 0.99, 1.0), 1.2, 1.32, -0.04, (0.0, 0.0, 0.015)),
}


def palette(frame, name):
    if name not in PALETTES:
        return frame
    gain, sat, con, lift, tint = PALETTES[name]
    f = frame * np.array(gain, np.float32)
    grey = f.mean(-1, keepdims=True)
    f = grey + (f - grey) * sat
    f = (f - 0.5) * con + 0.5 + lift
    shadow = (1 - grey) ** 2
    f = f + np.array(tint, np.float32) * shadow
    return np.clip(f, 0, 1)


# ---------------------------------------------------------------- music styles (swap the instruments in ep1.score)
def music_style(style, ep1, animate):
    """Swap the instruments used by ep1.score() for this video's music style. 'lofi' keeps the original."""
    SR = ep1.SR
    note = animate.note

    def pluck(m, dur, vel=0.5):  # acoustic guitar-like (Karplus-Strong)
        n = int(dur * SR)
        p = max(2, int(SR / note(m)))
        buf = np.random.default_rng(int(m)).uniform(-1, 1, p)
        blocks = []
        for _ in range(n // p + 1):  # one period at a time: averaging with the neighbour = string damping
            blocks.append(buf.copy())
            buf = 0.996 * 0.5 * (buf + np.roll(buf, -1))
        return np.concatenate(blocks)[:n] * vel * 0.3

    def strings(ms, dur):  # slow, warm ensemble for orchestral
        n = int(dur * SR)
        t = np.arange(n) / SR
        s = np.zeros(n)
        for m in ms:
            for d in (-0.12, -0.04, 0.04, 0.12):
                f = note(m) * 2 ** (d / 12) * (1 + 0.003 * np.sin(2 * np.pi * 5 * t))
                s += np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t)
        env = np.minimum(1, t / 1.8) * np.minimum(1, (dur - t) / 1.0)
        return s * env / (len(ms) * 4) * 0.28

    def soft_keys(m, dur, vel=0.5):  # felt-piano for orchestral melodies
        return animate.piano(m, dur, vel * 0.7)

    def saw_pad(ms, dur):  # retro synth pad
        n = int(dur * SR)
        t = np.arange(n) / SR
        s = np.zeros(n)
        for m in ms:
            for d in (-0.1, 0.1):
                ph = (note(m) * 2 ** (d / 12) * t) % 1.0
                s += 2 * ph - 1
        k = np.ones(64) / 64
        s = np.convolve(s, k, mode="same")  # soften the buzz
        env = np.minimum(1, t / 0.6) * np.minimum(1, (dur - t) / 0.8)
        return s * env / (len(ms) * 2) * 0.2

    def synth_lead(m, dur, vel=0.5):
        n = int(min(dur, 0.6) * SR)
        t = np.arange(n) / SR
        ph = (note(m) * t) % 1.0
        sq = np.where(ph < 0.5, 1.0, -1.0)
        return np.convolve(sq, np.ones(24) / 24, mode="same") * np.exp(-t * 4) * vel * 0.16

    swaps = {"acoustic": (animate.pad, pluck), "orchestral": (strings, soft_keys), "synthwave": (saw_pad, synth_lead)}
    ep1.pad, ep1.piano = swaps.get(style, (animate.pad, animate.piano))


# ---------------------------------------------------------------- on-screen devices
def draw_datestamp(img, font, fb, fm, text, place, alpha, W, H):
    """Big date stamp, bottom-left (chapter_style = date_stamps)."""
    d = ImageDraw.Draw(img, "RGBA")
    f1, f2 = font(fb, H * 0.085), font(fm, H * 0.032)
    x, y = W * 0.06, H * 0.58
    d.rectangle([x - W * 0.012, y + H * 0.01, x - W * 0.006, y + H * 0.16], fill=(255, 196, 120, int(230 * alpha)))
    d.text((x, y), text.upper(), font=f1, fill=(255, 246, 232, int(255 * alpha)), stroke_width=3,
           stroke_fill=(10, 8, 12, int(200 * alpha)))
    if place:
        d.text((x + 4, y + H * 0.11), place, font=f2, fill=(230, 220, 205, int(240 * alpha)), stroke_width=2,
               stroke_fill=(10, 8, 12, int(200 * alpha)))


def draw_meter(img, font, fb, fm, label, value, u, alpha, W, H):
    """Running counter that ticks up to value (chapter_style = progress_meter). u = 0..1 progress of the tick."""
    d = ImageDraw.Draw(img, "RGBA")
    m = re.search(r"[\d,.]+", value)
    shown = value
    if m:
        target = float(m.group().replace(",", ""))
        cur = target * min(1.0, u) ** 0.6
        num = f"{cur:,.0f}" if target >= 10 or "," in m.group() else f"{cur:.1f}"
        shown = value[:m.start()] + num + value[m.end():]
    f1, f2 = font(fb, H * 0.12), font(fm, H * 0.035)
    tw = d.textlength(shown, font=f1)
    d.rectangle([0, 0, W, H], fill=(6, 7, 12, int(120 * alpha)))
    d.text(((W - tw) / 2, H * 0.36), shown, font=f1, fill=(255, 226, 170, int(255 * alpha)))
    lw = d.textlength(label, font=f2)
    d.text(((W - lw) / 2, H * 0.53), label, font=f2, fill=(240, 232, 220, int(240 * alpha)))


def draw_chat(img, font, fm, msgs, t, t0, t1, W, H, names):
    """Chat bubbles stacked on the right (companion = chat_messages). msgs: [[who, text, at 0..1]]"""
    d = ImageDraw.Draw(img, "RGBA")
    f, fs = font(fm, H * 0.03), font(fm, H * 0.02)
    shown = [m for m in msgs if t >= t0 + (t1 - t0) * m[2]]
    y = H * 0.16
    x_r = W * 0.95
    for who, text, at in shown[-5:]:
        ts = t0 + (t1 - t0) * at
        al = min(1, (t - ts) / 0.25, max(0, (t1 - t) / 0.3))
        mine = who == "tony" or who == "me"
        words, linesx, cur = text.split(), [], ""
        for w in words:
            if d.textlength((cur + " " + w).strip(), font=f) > W * 0.26:
                linesx.append(cur)
                cur = w
            else:
                cur = (cur + " " + w).strip()
        linesx.append(cur)
        bw = max(d.textlength(ln, font=f) for ln in linesx) + W * 0.024
        bh = len(linesx) * H * 0.04 + H * 0.045
        x0 = x_r - bw if mine else x_r - W * 0.3
        col = (70, 140, 255, int(235 * al)) if mine else (245, 245, 248, int(235 * al))
        tc = (255, 255, 255, int(255 * al)) if mine else (20, 20, 28, int(255 * al))
        d.rounded_rectangle([x0, y, x0 + bw, y + bh], radius=int(H * 0.02), fill=col)
        d.text((x0 + W * 0.012, y + H * 0.008), names.get(who, who), font=fs, fill=tc)
        for i, ln in enumerate(linesx):
            d.text((x0 + W * 0.012, y + H * 0.035 + i * H * 0.04), ln, font=f, fill=tc)
        y += bh + H * 0.015
