"""Illustrated "how it works" cards for AI-tool Shorts, used when the maker's press kit allows no media use.

They are explainer cards in the channel's own design, deliberately not app screens: no logo, no window, no
buttons, no copied interface. The tool's name only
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


def icon(d, kind, cx, cy, r):
    """A simple drawn symbol for each step (no app imagery)."""
    d.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], fill=GOLD)
    k = r * 0.5
    if kind == "upload":
        upload_icon(d, cx, cy, r * 1.0, NAVY)
    elif kind == "chat":
        box(d, cx - k * 1.2, cy - k * 0.9, cx + k * 1.2, cy + k * 0.6, k * 0.35, fill=NAVY)
        d.polygon([((cx - k * 0.6) * S, (cy + k * 0.5) * S), ((cx - k * 0.9) * S, (cy + k * 1.2) * S),
                   ((cx - k * 0.1) * S, (cy + k * 0.5) * S)], fill=NAVY)
    elif kind == "audio":
        for i, hh in enumerate((0.5, 1.0, 1.4, 0.8, 1.2, 0.6)):
            x = cx - k * 1.25 + i * k * 0.5
            box(d, x, cy - k * hh * 0.7, x + k * 0.28, cy + k * hh * 0.7, k * 0.12, fill=NAVY)
    else:
        tick(d, cx - k * 0.8, cy - k * 0.7, k * 1.6, NAVY)


def screen(tool, sc, n, total):
    """An explainer card, deliberately NOT an app screen: no window, no buttons, no copied layout. It says in
    words what happens in each step, so nobody can take it for the real app (owner, 14 Dec 2026)."""
    img = Image.new("RGB", (W * S, H * S), NAVY)
    d = ImageDraw.Draw(img)
    for y in range(H * S):
        t = y / (H * S)
        d.line([(0, y), (W * S, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(NAVY, NAVY2)))
    kind = sc.get("type") if sc.get("type") in TYPES else "steps"
    d.text((80 * S, 80 * S), f"HOW {str(tool).upper()[:22]} WORKS", font=font("Bold", 30), fill=GOLD)
    # step dots
    for i in range(total):
        x = 80 + i * 44
        d.ellipse([x * S, 136 * S, (x + 24) * S, 160 * S], fill=GOLD if i < n else (70, 76, 100))
    icon(d, kind, W / 2, 360, 120)
    f = font("ExtraBold", 64)
    lines = wrap(d, sc.get("step", ""), f, 920)[:2]
    y = 540
    for ln in lines:
        d.text(((W / 2) * S - d.textlength(ln, font=f) / 2, y * S), ln, font=f, fill=(255, 255, 255))
        y += 80
    y += 30
    items = [str(i) for i in (sc.get("items") or [])][:3]
    if kind == "chat":
        items = [x for x in (sc.get("user"), sc.get("reply")) if x][:2] or items
    small = font("Medium", 34)
    for it in items:
        ls = wrap(d, it, small, 820)[:3]
        bh = len(ls) * 46 + 44
        box(d, 110, y, W - 110, y + bh, 24, fill=(36, 42, 66))
        yy = y + 22
        for ln in ls:
            d.text((140 * S, yy * S), ln, font=small, fill=(230, 228, 220))
            yy += 46
        y += bh + 20
        if y > H - 260:
            break
    # unmistakable label, big enough to read on a phone
    lab = "Our illustration, not the real app"
    lf = font("Bold", 30)
    tw = d.textlength(lab, font=lf) / S
    box(d, W / 2 - tw / 2 - 30, H - 150, W / 2 + tw / 2 + 30, H - 90, 30, outline=GOLD, width=3)
    d.text(((W / 2 - tw / 2) * S, (H - 140) * S), lab, font=lf, fill=GOLD)
    return img.resize((W, H), Image.LANCZOS)


PLAN = """Plan {n} simple app-style screens that ILLUSTRATE how a person uses the AI tool "{tool}", for a YouTube
Short. Use ONLY features stated in these verified facts; never invent a feature, number or result.
FACTS:
{facts}
Each card is one step, explained in words (these are explainer cards, not pictures of the app). Types: upload (files going in: items = 2-4 short file names), chat (user = a realistic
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
