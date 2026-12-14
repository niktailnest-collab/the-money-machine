"""Illustrated "how it works" screens for AI-tool Shorts, used when the maker's press kit allows no media use.

They are drawn in the channel's own design, NOT the tool's: no logo, no copied interface. The tool's name only
appears as plain text, and every screen carries an "ILLUSTRATION" tag, so nobody mistakes it for the real app
(owner, 14 Dec 2026). What the screens show comes only from the verified research claims.

python studio/demo_cards.py "<tool>" <slug>   -> episodes/<slug>/media/illus_<n>.png + entries in media/media.json
python studio/demo_cards.py --sample <out.png>  (a sample sheet, no AI)
"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
FONTS = os.path.join(ROOT, "assets", "fonts")
S = 2  # drawn at 2x, then scaled down: smooth edges
W, H = 1080, 1350  # 4:5 portrait: fills most of a Short's screen, framed by studio/film.py's Media shot

NAVY, NAVY2, PANEL, INK, DIM, GOLD, LINE = (17, 20, 32), (30, 35, 56), (250, 248, 243), (28, 30, 40), \
    (120, 122, 135), (242, 194, 123), (226, 222, 214)
CREDIT = "Illustration, not the real app"
TYPES = ("upload", "chat", "steps", "result", "audio")


def font(weight, size):
    return ImageFont.truetype(os.path.join(FONTS, f"Poppins-{weight}.ttf"), int(size * S))


def wrap(d, text, f, width):
    words, lines, cur = str(text).split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= width * S or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def text_block(d, xy, text, f, width, fill, gap=1.3, max_lines=6):
    x, y = xy
    lines = wrap(d, text, f, width)[:max_lines]
    for ln in lines:
        d.text((x * S, y * S), ln, font=f, fill=fill)
        y += f.size / S * gap
    return y


def box(d, x0, y0, x1, y1, r, fill=None, outline=None, width=1):
    d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=r * S, fill=fill, outline=outline,
                        width=width * S)


def tick(d, x, y, size, fill):
    d.line([(x * S, (y + size * 0.55) * S), ((x + size * 0.38) * S, (y + size * 0.9) * S),
            ((x + size) * S, (y + size * 0.15) * S)], fill=fill, width=int(size * 0.16 * S), joint="curve")


def upload_icon(d, cx, cy, size, fill):
    w = int(size * 0.1 * S)
    d.line([(cx * S, (cy - size * 0.35) * S), (cx * S, (cy + size * 0.25) * S)], fill=fill, width=w)
    d.line([((cx - size * 0.28) * S, (cy - size * 0.08) * S), (cx * S, (cy - size * 0.38) * S),
            ((cx + size * 0.28) * S, (cy - size * 0.08) * S)], fill=fill, width=w, joint="curve")
    d.line([((cx - size * 0.4) * S, (cy + size * 0.45) * S), ((cx + size * 0.4) * S, (cy + size * 0.45) * S)],
           fill=fill, width=w)


def screen(tool, sc, n, total):
    img = Image.new("RGB", (W * S, H * S), NAVY)
    d = ImageDraw.Draw(img)
    for y in range(H * S):  # soft vertical gradient
        t = y / (H * S)
        d.line([(0, y), (W * S, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(NAVY, NAVY2)))
    # step caption above the window: what the viewer should read
    d.text((70 * S, 70 * S), f"STEP {n} OF {total}", font=font("Bold", 30), fill=GOLD)
    text_block(d, (70, 112), sc.get("step", ""), font("ExtraBold", 56), 940, (255, 255, 255), gap=1.15, max_lines=2)
    # window with soft shadow
    x0, y0, x1, y1 = 60, 290, W - 60, H - 70
    sh = Image.new("L", img.size, 0)
    ImageDraw.Draw(sh).rounded_rectangle([(x0 + 6) * S, (y0 + 18) * S, (x1 + 6) * S, (y1 + 18) * S], radius=36 * S,
                                         fill=150)
    img.paste((0, 0, 0), (0, 0), sh.filter(ImageFilter.GaussianBlur(24 * S)))
    d = ImageDraw.Draw(img)
    box(d, x0, y0, x1, y1, 36, fill=PANEL)
    box(d, x0, y0, x1, y0 + 86, 36, fill=(238, 235, 228))
    d.rectangle([x0 * S, (y0 + 50) * S, x1 * S, (y0 + 86) * S], fill=(238, 235, 228))
    for i, c in enumerate(((236, 106, 94), (244, 191, 79), (98, 197, 84))):
        d.ellipse([(x0 + 34 + i * 30) * S, (y0 + 34) * S, (x0 + 52 + i * 30) * S, (y0 + 52) * S], fill=c)
    d.text(((x0 + 140) * S, (y0 + 24) * S), str(tool)[:28], font=font("Bold", 30), fill=INK)
    tag = "ILLUSTRATION"
    tf = font("Bold", 20)
    tw = d.textlength(tag, font=tf) / S
    box(d, x1 - tw - 64, y0 + 24, x1 - 30, y0 + 62, 19, fill=NAVY)
    d.text(((x1 - tw - 47) * S, (y0 + 31) * S), tag, font=tf, fill=GOLD)
    cx0, cy, cw = x0 + 44, y0 + 130, x1 - x0 - 88
    kind = sc.get("type") if sc.get("type") in TYPES else "steps"
    body, small = font("Medium", 32), font("Medium", 26)
    if sc.get("title"):
        cy = text_block(d, (cx0, cy), sc["title"], font("Bold", 38), cw, INK, max_lines=2) + 18
    items = [str(i) for i in (sc.get("items") or [])][:4]
    if kind == "upload":
        box(d, cx0, cy, cx0 + cw, cy + 300, 26, outline=(190, 185, 175), width=3)
        upload_icon(d, cx0 + cw / 2, cy + 120, 110, (170, 165, 155))
        tf2 = font("Medium", 28)
        t = "Drop files here"
        d.text(((cx0 + cw / 2) * S - d.textlength(t, font=tf2) / 2, (cy + 200) * S), t, font=tf2, fill=DIM)
        cy += 340
        for it in items:
            box(d, cx0, cy, cx0 + cw, cy + 84, 18, fill=(255, 255, 255), outline=LINE, width=2)
            box(d, cx0 + 20, cy + 20, cx0 + 64, cy + 64, 8, fill=GOLD)
            d.text(((cx0 + 86) * S, (cy + 22) * S), it[:40], font=small, fill=INK)
            tick(d, cx0 + cw - 62, cy + 26, 32, (80, 170, 110))
            cy += 100
    elif kind == "chat":
        if sc.get("user"):
            f = body
            lines = wrap(d, sc["user"], f, cw * 0.7)[:4]
            bw = max(d.textlength(ln, font=f) for ln in lines) / S + 56
            bh = len(lines) * 44 + 40
            box(d, cx0 + cw - bw, cy, cx0 + cw, cy + bh, 26, fill=GOLD)
            text_block(d, (cx0 + cw - bw + 28, cy + 18), sc["user"], f, cw * 0.7, (40, 28, 8), max_lines=4)
            cy += bh + 30
        if sc.get("reply"):
            f = body
            lines = wrap(d, sc["reply"], f, cw * 0.82)[:7]
            bh = len(lines) * 44 + 40
            box(d, cx0, cy, cx0 + cw * 0.9, cy + bh, 26, fill=(255, 255, 255), outline=LINE, width=2)
            text_block(d, (cx0 + 28, cy + 18), sc["reply"], f, cw * 0.82, INK, max_lines=7)
            cy += bh + 30
        box(d, cx0, y1 - 120, cx0 + cw, y1 - 44, 38, fill=(255, 255, 255), outline=LINE, width=2)
        d.text(((cx0 + 30) * S, (y1 - 102) * S), "Ask anything…", font=small, fill=DIM)
    elif kind == "audio":
        box(d, cx0, cy, cx0 + cw, cy + 330, 28, fill=NAVY)
        import math
        for i in range(44):
            hgt = 30 + 110 * abs(math.sin(i * 0.55) * math.cos(i * 0.21))
            x = cx0 + 40 + i * (cw - 80) / 44
            box(d, x, cy + 150 - hgt / 2, x + 9, cy + 150 + hgt / 2, 4, fill=GOLD if i < 18 else (90, 96, 120))
        d.ellipse([(cx0 + 40) * S, (cy + 240) * S, (cx0 + 110) * S, (cy + 310) * S], fill=GOLD)
        d.polygon([((cx0 + 66) * S, (cy + 258) * S), ((cx0 + 66) * S, (cy + 292) * S), ((cx0 + 94) * S, (cy + 275) * S)],
                  fill=NAVY)
        box(d, cx0 + 140, cy + 268, cx0 + cw - 40, cy + 280, 6, fill=(90, 96, 120))
        box(d, cx0 + 140, cy + 268, cx0 + 140 + (cw - 180) * 0.4, cy + 280, 6, fill=GOLD)
        cy += 370
        for it in items:
            cy = text_block(d, (cx0, cy), "•  " + it, body, cw, INK, max_lines=2) + 8
    else:  # steps / result: a clean list
        for i, it in enumerate(items, 1):
            box(d, cx0, cy, cx0 + cw, cy + 110, 22, fill=(255, 255, 255), outline=LINE, width=2)
            d.ellipse([(cx0 + 24) * S, (cy + 30) * S, (cx0 + 74) * S, (cy + 80) * S],
                      fill=GOLD if kind == "steps" else (80, 170, 110))
            if kind == "steps":
                mf = font("Bold", 28)
                d.text(((cx0 + 49) * S - d.textlength(str(i), font=mf) / 2, (cy + 36) * S), str(i), font=mf, fill=NAVY)
            else:
                tick(d, cx0 + 36, cy + 42, 26, (255, 255, 255))
            nl = min(2, len(wrap(d, it, small, cw - 130)))
            text_block(d, (cx0 + 96, cy + (110 - nl * 32.5) / 2 - 4), it, small, cw - 130, INK, gap=1.25, max_lines=2)
            cy += 128
    return img.resize((W, H), Image.LANCZOS)


PLAN = """Plan {n} simple app-style screens that ILLUSTRATE how a person uses the AI tool "{tool}", for a YouTube
Short. Use ONLY features stated in these verified facts; never invent a feature, number or result.
FACTS:
{facts}
Each screen is one step. Types: upload (files going in: items = 2-4 short file names), chat (user = a realistic
short request, reply = a short answer the tool could give), steps (items = 2-4 short actions), result (items = 2-4
short things you get), audio (an audio output: items = 1-3 short notes).
Keep every text short (step: max 7 words; items: max 6 words each; user: max 14 words; reply: max 30 words).
No brand logos, no prices, no "make money" promises, no instructions to the viewer.
Return JSON {{"screens": [{{"type": "...", "step": "Upload your sources", "title": "optional short heading",
"items": [], "user": "", "reply": ""}}]}}"""


def make(tool, slug, n=3):
    from studio import ai
    d = os.path.join(ROOT, "episodes", slug)
    research = json.load(open(os.path.join(d, "research.json"), encoding="utf-8"))
    facts = "\n".join(f"- {c['claim']}" for c in research.get("claims", [])[:40])
    r = ai.generate(PLAN.format(n=n, tool=tool, facts=facts), want_json=True, max_tokens=1500)
    screens = [s for s in (r.get("screens", []) if isinstance(r, dict) else []) if isinstance(s, dict)][:n]
    if not screens:
        print("[demo] no usable plan", flush=True)
        return []
    md = os.path.join(d, "media")
    os.makedirs(md, exist_ok=True)
    mp = os.path.join(md, "media.json")
    meta = json.load(open(mp)) if os.path.exists(mp) else {"tool": tool, "items": []}
    meta["items"] = [m for m in meta.get("items", []) if m.get("kind") != "illustration"]
    for i, sc in enumerate(screens, 1):
        name = f"illus_{i}.png"
        screen(tool, sc, i, len(screens)).save(os.path.join(md, name))
        meta["items"].append({"file": name, "kind": "illustration", "what": f"step {i}: {sc.get('step', '')}",
                              "allowed": True, "credit": CREDIT, "screen": sc})
    json.dump(meta, open(mp, "w"), indent=1, ensure_ascii=False)
    print(f"[demo] {len(screens)} illustrated screens for {tool}", flush=True)
    return screens


SAMPLE = [
    {"type": "upload", "step": "Add your notes and PDFs", "title": "New notebook",
     "items": ["Lecture notes.pdf", "Chapter 4 slides", "Interview transcript"]},
    {"type": "chat", "step": "Ask questions about them", "user": "What are the three main causes it mentions?",
     "reply": "Your sources point to three causes: rising costs, slower demand and a supply gap. Each answer links "
              "back to the page it came from."},
    {"type": "audio", "step": "Get a spoken summary", "title": "Audio overview",
     "items": ["Two voices talk through your notes", "Made from your own sources"]},
    {"type": "result", "step": "What you end up with", "title": "Your notebook",
     "items": ["Answers with page references", "A study guide", "An audio overview"]},
]

if __name__ == "__main__":
    if sys.argv[1] == "--sample":
        ims = [screen("NotebookLM", sc, i, len(SAMPLE)) for i, sc in enumerate(SAMPLE, 1)]
        sheet = Image.new("RGB", (W * len(ims) + 20 * (len(ims) - 1), H), (255, 255, 255))
        for i, im in enumerate(ims):
            sheet.paste(im, (i * (W + 20), 0))
        sheet.resize((sheet.width // 2, sheet.height // 2), Image.LANCZOS).save(sys.argv[2])
    else:
        make(sys.argv[1], sys.argv[2])
