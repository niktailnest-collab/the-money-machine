"""The builder: makes the features the studio learns it needs (owner, 20 Dec 2026: "it should have no limits with
what it can do with the videos... we never know the future and what new things might come... it should be free").

When the strategist's rule check finds an idea our engine can't do yet (a new kind of graphic, a gesture, a
full-frame effect, a sound, an object someone holds, a way to move between scenes), the idea goes to
data/playbook.json "needs_build". Every day this takes the oldest open ideas (up to MAX_PER_DAY) and has the free AI
write each as a NEW file in engine/extras/ (the workshop: it never edits the core engine). It is told the engine's
real drawing API, the coordinate system of its feature type, and shown a working workshop file of the same type.
A feature is only kept when:
  1. the code is safe (no network, files, secrets or other programs, no changing the engine from inside; the same
     limits as the Doctor), and loads within a time limit,
  2. it passes the checks for its type, done in code on test renders: it draws something, stays inside its box,
     a gesture's hands are where a body can reach, an effect or transition never flashes more than 3 times a
     second and never hides a face for long, a transition covers the cut and clears again, a sound is real, short
     and click-free,
  3. everything still compiles and every test passes (the tests draw every feature there is),
  4. a vision AI looking at the test renders (several moments of its animation, on a sample set with a character)
     agrees it shows the idea and looks right.
Then the rule goes back on trial, the writers see the new feature, and the owner gets a Telegram message.
Two failed tries on one day, twice: the idea is parked and listed in Plans with what went wrong, in plain words.
If an idea needs an outside service, the owner is asked for a free key instead (never a paid one).

python studio/builder.py                 -> build the next ideas (at most MAX_PER_DAY a day)
python studio/builder.py "<idea>"        -> build this idea now (the owner's /build command)
python studio/builder.py --sheet out.png -> a contact sheet of every workshop feature (to look at them)
"""
import ast
import datetime
import importlib
import json
import math
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import ai, doctor  # noqa: E402

PATH = re.compile(r"^engine/extras/[a-z][a-z0-9_]{2,30}\.py$")
IMPORTS_OK = re.compile(r"^\s*(import (math|random|colorsys|re|numpy as np|numpy|cairocffi as cairo|cairocffi)"
                        r"|from (math|random|colorsys|engine(\.\w+)?) import [\w, ]+)\s*(#.*)?$")
BAD_CALLS = {"open", "eval", "exec", "compile", "__import__", "globals", "locals", "vars", "getattr", "setattr",
             "delattr", "input", "breakpoint", "exit", "quit", "memoryview", "help"}
MAX_LINES = 260
# reaching the system through a module the feature may import (e.g. SH.os.unlink) or through Python's own internals
SNEAKY = re.compile(r"\bos\.|\bsys\.|\bpathlib\b|importlib|__builtins__|__subclasses__|__globals__|__code__|"
                    r"\bcompile\(|\bglobals\(|\bvars\(|\bsetattr\(|\bdelattr\(|\bopen\(")
# what a feature may import, checked on the parsed code (a line-by-line look missed `x = 1; import os` and
# `from engine.cartoon import os as q`): these outside modules, and from the engine only these modules (they never
# touch files) and names that are not themselves modules
STD_OK = {"math", "random", "colorsys", "re", "numpy", "cairocffi"}
ENGINE_OK = {"engine", "engine.extras", "engine.extras.kit", "engine.shows", "engine.puppet", "engine.stage",
             "engine.cartoon_spec"}
SUBMODULES_OK = {"numpy.random", "numpy.linalg", "numpy.fft"}
# names that read or write files or load native code wherever they appear (numpy, cairo, cffi)
NO_ATTR = {"tofile", "fromfile", "dump", "write_to_png", "write_to_png_stream", "create_from_png", "ffi", "dlopen",
           "ctypes", "ctypeslib", "memmap", "open_memmap", "DataSource", "SVGSurface", "PDFSurface", "PSSurface",
           "ScriptDevice", "system", "popen", "environ"}
# ...and on an imported outside module (numpy's file functions; ctx.save() is fine)
NO_MODULE_ATTR = {"save", "savez", "savez_compressed", "savetxt", "load", "loadtxt", "genfromtxt", "fromregex",
                  "lib", "f2py", "distutils", "testing", "cairo"}
MAX_PER_DAY = 3  # ideas a day from the queue (each has two tries; the owner's own /build is always done now)
TYPES = ("graphic", "gesture", "effect", "sound", "prop", "transition")

# ---------------------------------------------------------------------------------------------- the engine, in words
API = """THE ENGINE YOU BUILD ON (import inside your functions, e.g. `from engine.extras import kit as K`):
engine/extras/kit.py, the workshop's toolbox (use it, it keeps the house style):
{kit}
engine/shows.py (as SH): SH.text(ctx, s, x, y, size, rgb, align="center", stroke=0) (y is the BASELINE; stroke = a
  dark outline width, use 6-10 for white text over pictures), SH.fit(ctx, s, size, max_w) -> a size that fits,
  SH.card(ctx, x, y, w, h, rgb, r=26) (a rounded card with outline and drop shadow), SH.counting(value, u) (a
  number in a text counting up: "$22,000" at u=0.5 -> "$11,000"), SH.ease, SH.pop, SH.pin(ctx, x, y, rgb) (map pin
  whose tip is at x,y). Font: Poppins bold. Colours SH.INK, SH.GOLD, SH.TEAL, SH.RED, SH.GREEN, SH.PAPER, SH.NAVY.
engine/puppet.py (as P): P._rrect(ctx, x, y, w, h, r), P._ellipse(ctx, cx, cy, rx, ry), P._fill_stroke(ctx, rgb,
  lw) (fill + the dark outline P.OUTLINE), P.shade(rgb, k). Gestures it knows (hand targets): {poses}
cairo basics: ctx.save()/restore() around every transform; ctx.set_source_rgb(a)(r, g, b[, a]) with 0..1 floats;
  ctx.move_to/line_to/curve_to/arc(x, y, r, a0, a1)/close_path, then fill()/stroke(); ctx.set_line_width(w);
  ctx.set_line_cap(1) (round); ctx.push_group() ... ctx.pop_group_to_source(); ctx.paint_with_alpha(a) to fade a
  whole drawing; cairo.LinearGradient / RadialGradient (import cairocffi as cairo).
THE LOOK: flat, friendly, modern cartoon: solid fills, a dark outline (lw 5-8 at 1600x900), one soft drop shadow,
  rounded corners, bold short words, the colours above. Big and readable on a phone. Things animate in with eased
  motion (K.seg / K.back), then hold still and readable. No real logos, brands, app screens, real people or famous
  characters (a generic phone or window is fine, labelled with the film's own words only). Nothing flashes faster
  than 3 times a second.
EVERY FEATURE IN THE WORKSHOP NOW (don't build one again; build what is missing): {existing}"""

GUIDE = {
    "graphic": """TYPE graphic: KIND = "name" + def draw(ctx, show, u). Draws an explainer graphic in a 1600x900 box
  (0,0 top left; the engine scales and centres it over the softened set, so draw ONLY inside x 40..1560, y 40..860).
  show = {"kind", "value", "label", "items"}: the film's own words for the line (value: a number or short text like
  "$4,200"; label: up to 5 words; items: a list of up to 4-5 short texts). Any of them may be missing or empty:
  always have a sensible fallback, never crash, never draw "None". Texts can be longer than you expect: fit them
  (K.fit) or cut them. u = 0..1 progress: the animation plays out by about u = 0.8 and then holds (the same picture
  at u = 1). demo: give a realistic sample show.""",
    "gesture": """TYPE gesture: POSE = "name" + HANDS = {"lx", "ly", "rx", "ry", "tilt", "lean"}: where the two hands go,
  in body units: x = out to that side from the body's centre line (negative = across the body), y = down from the
  face centre (top of head -60, chin 70, shoulders 108, chest 170, belt 300); the arm (about 160 units long from the
  shoulder at x 62, y 112) bends by itself. "l" is the near hand (it holds props), "r" the far hand. tilt = head
  degrees (-15..15), lean = body (-8..10). Optional motion keys: "typing": 1 (hands tap), "clap": 1 (hands part and
  meet), "pump": 1 (both fists bounce), "thumb": 1 (near hand thumbs up), "phone": 1 (near hand holds a phone),
  "paper": 1 (holds up a sheet). A gesture is only the HANDS dict: no draw function. Keep hands where a body can
  reach and the face visible.""",
    "effect": """TYPE effect: EFFECT = "name" + def draw(ctx, t, u, fw, fh, label=""). Drawn over the WHOLE finished
  frame (fw x fh pixels: 1920x1080 wide or 1080x1920 for Shorts: use fractions of fw/fh, and min(fw, fh) for sizes)
  for the length of one line: t = seconds in the film, u = 0..1 through the line. label = optional short words the
  scene gives (draw them only if not empty). Keep faces readable: an effect frames, tints, decorates or moves the
  picture (K.snapshot + K.repaint to zoom or shake it); it never covers the middle of the frame with solid colour
  for more than a moment. Optional: HOLD = 0.2 freezes the picture from that point of the line (a freeze-frame).
  Nothing may flash faster than 3 times a second. Optional SFX = a sound name.""",
    "sound": """TYPE sound: SOUND = "name" + def make(sr, rng) -> a 1-D float numpy array (sr samples a second, rng =
  numpy Generator for noise). 0.1-3 seconds, peak about 0.5, fade in and out (no clicks), synthesized only (sines,
  noise, envelopes; no samples, no copyrighted melodies).""",
    "prop": """TYPE prop: PROP = "name" + def draw(ctx, x, y, scale, t). An object a character holds in their hand or
  has standing on their desk: draw it centred on (x, y), about 100*scale tall and at most 120*scale wide (the
  engine gives scale 0.8 in the hand, so it is about 2/3 of a head tall), upright, in the flat style with a dark outline
  (lw about 5*scale). t = seconds (for a gentle idle motion like steam; optional). Words on it are fine but short.
  Optional SFX = a sound name for when it is handed over.""",
    "transition": """TYPE transition: TRANSITION = "name" + def draw(ctx, u, fw, fh). How a scene begins: drawn over the
  frames around the cut between two scenes, u = 0..1 through it (fw x fh pixels, wide or upright). At u = 0 draw
  nothing; it covers more and more, at u = 0.5 the frame must be COMPLETELY covered (the cut happens under it); then
  it uncovers, and at u = 1 nothing is drawn. One smooth movement (no flashing). Optional DURATION = seconds
  (0.3-1.5, default 0.8) and SFX = a sound name.""",
}

PROMPT = """You extend an animated YouTube studio's engine. Films are 2D cut-out cartoons drawn in code with cairo
(characters on painted sets, explainer graphics, captions, sound effects). Build this NEW feature:

IDEA: {idea}
WHAT IT NEEDS: {needs}
{hint}
How the workshop works:
{workshop}
{api}

{guide}

A WORKING WORKSHOP FILE TO LEARN FROM (same style; build something new, don't copy it):
```python
{example}
```

Write ONE new Python file. Only the standard library math/random/colorsys, numpy and cairocffi, and the engine
helpers above; no files, network, os, sys, subprocess, eval/exec/open/getattr, and never change the engine's own
variables. At most {max_lines} lines. The file's KIND / POSE / EFFECT / SOUND / PROP / TRANSITION value must be the
same as "name", and DESCRIBE says in one short line what it looks (or sounds) like and when a film would use it.
Choose the type that fits the idea best ({types}); if the idea is really several things, build the one that
matters most.
Return JSON {{"name": "short_snake_case", "type": "{types_bar}",
 "code": "the whole file", "demo": {{"show": {{...}}}} for a graphic (a realistic sample show), {{"label": "..."}}
 for an effect that uses a label, {{}} otherwise,
 "outside_service": "" or the free outside service this truly can't be done without}}"""

CHECK = """These are test renders of a new {kind} for an animated YouTube channel (flat 2D cartoon style). {how}
The feature should be: {idea}
Look carefully. JSON {{"shows_the_idea": true|false, "looks_good": true|false (clean, readable, in a flat friendly
cartoon style, not broken: nothing cut off at the edges, no garbled or overlapping text, no messy overlaps),
"notes": "what's wrong, if anything, in one or two sentences"}}"""

HOW = {
    "graphic": "Left: halfway through its animation; right: finished (it stays like that while shown).",
    "gesture": "The same character doing the gesture, facing right and facing left, at two moments.",
    "effect": "A sample scene with the effect near the start, middle and end of a line.",
    "prop": "Left: held in a standing character's hand; right: on a seated character's desk.",
    "transition": "Five moments through the transition between two scenes (left to right): it should cover the "
                  "picture fully in the middle frame and be gone at the ends.",
}


def playbook():
    from studio import strategist
    return strategist, strategist.load_playbook()


# ---------------------------------------------------------------------------------------------- safety
def safe(path, code):
    """Why this file can't be kept, or None."""
    if not PATH.match(path) or os.path.exists(os.path.join(ROOT, path)):
        return f"bad or existing path {path}"
    lines = code.splitlines()
    if len(lines) > MAX_LINES:
        return f"too long ({len(lines)} lines)"
    for ln in lines:
        s = ln.strip()
        if s.startswith(("import ", "from ")) and not IMPORTS_OK.match(s):
            return f"import not allowed: {s[:60]}"
    if doctor.RISKY.search(code) or SNEAKY.search(code):
        return "uses network, files, secrets or other programs"
    if not re.search(r"^DESCRIBE\s*=", code, re.M):
        return "no DESCRIBE"
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return f"syntax error line {e.lineno}: {e.msg}"
    mods, outside, engine_mods = set(), {}, {}
    for n in ast.walk(tree):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            mods |= {a.asname or a.name.split(".")[0] for a in n.names}
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name not in STD_OK:
                    return f"import not allowed: {a.name}"
                outside[a.asname or a.name] = importlib.import_module(a.name)
        elif isinstance(n, ast.ImportFrom):
            m = n.module or ""
            if n.level or (m not in STD_OK and m not in ENGINE_OK):
                return f"import not allowed: from {m}"
            for a in n.names:
                obj = getattr(importlib.import_module(m), a.name, None)
                if obj is None and m in ENGINE_OK:
                    try:
                        obj = importlib.import_module(f"{m}.{a.name}")
                    except ImportError:
                        return f"import not allowed: from {m} import {a.name}"
                if type(obj).__name__ == "module" and obj.__name__ not in ENGINE_OK:
                    return f"import not allowed: {a.name} from {m} is a module ({obj.__name__})"
                if m in STD_OK:
                    outside[a.asname or a.name] = obj
                elif type(obj).__name__ == "module":
                    engine_mods[a.asname or a.name] = obj
    for n in ast.walk(tree):
        if not isinstance(n, ast.Attribute):
            continue
        if n.attr in NO_ATTR:
            return f"uses {n.attr} (files or native code are not allowed in a feature)"
        if isinstance(n.value, ast.Name) and n.value.id in outside:
            if n.attr.startswith("_") or n.attr in NO_MODULE_ATTR:
                return f"uses {n.value.id}.{n.attr} (not allowed in a feature)"
            sub = getattr(outside[n.value.id], n.attr, None)
            if type(sub).__name__ == "module" and sub.__name__ not in SUBMODULES_OK:
                return f"uses the module {n.value.id}.{n.attr} (not allowed in a feature)"
        if isinstance(n.value, ast.Name) and n.value.id in engine_mods:  # (e.g. X.pkgutil from engine.extras)
            sub = getattr(engine_mods[n.value.id], n.attr, None)
            if type(sub).__name__ == "module" and sub.__name__ not in ENGINE_OK:
                return f"uses the module {n.value.id}.{n.attr} (not allowed in a feature)"
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in BAD_CALLS:
            return f"calls {n.func.id}() (not allowed in a feature)"
        if isinstance(n, ast.Attribute) and n.attr.startswith("__") and n.attr not in ("__init__", "__doc__"):
            return f"uses {n.attr} (not allowed in a feature)"
        if isinstance(n, ast.Name) and n.id in ("__builtins__", "__loader__", "__spec__"):
            return f"uses {n.id} (not allowed in a feature)"
        if isinstance(n, (ast.Global, ast.Nonlocal)):
            return "uses global/nonlocal (a feature keeps no state between frames)"
        targets = n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, (ast.AugAssign,
                                                                                            ast.AnnAssign)) \
            else n.targets if isinstance(n, ast.Delete) else []
        for tg in targets:
            base = tg
            while isinstance(base, (ast.Attribute, ast.Subscript)):
                base = base.value
            if base is not tg and isinstance(base, ast.Name) and base.id in mods:
                return f"changes the engine's own {ast.unparse(tg)[:40]} (a feature may only add, never change)"
    return None


class _Timeout(Exception):
    pass


def _limited(fn, secs=60):
    """fn() with a time limit (a feature that loops forever never hangs the builder)."""
    import signal
    import threading
    if threading.current_thread() is not threading.main_thread() or not hasattr(signal, "SIGALRM"):
        return fn()

    def stop(*_):
        raise _Timeout(f"took longer than {secs}s")
    old = signal.signal(signal.SIGALRM, stop)
    signal.alarm(secs)
    try:
        return fn()
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)


# ---------------------------------------------------------------------------------------------- test renders
def backdrop(ctx, w, h, variant=0):
    """A sample set drawn in code (the builder has no painted sets): a room with a window, shelf, plant and floor.
    variant 1 is a different room at night (for transitions: the scene before and after)."""
    import cairocffi as cairo
    wall, wall2, floor = ((0.93, 0.83, 0.66), (0.86, 0.74, 0.56), (0.55, 0.40, 0.30)) if variant == 0 else \
        ((0.30, 0.36, 0.55), (0.24, 0.29, 0.46), (0.22, 0.20, 0.27))
    g = cairo.LinearGradient(0, 0, 0, h * 0.72)
    g.add_color_stop_rgb(0, *wall)
    g.add_color_stop_rgb(1, *wall2)
    ctx.rectangle(0, 0, w, h * 0.72)
    ctx.set_source(g)
    ctx.fill()
    ctx.rectangle(0, h * 0.72, w, h * 0.28)
    ctx.set_source_rgb(*floor)
    ctx.fill()
    win = (0.62, 0.84, 0.98) if variant == 0 else (0.08, 0.10, 0.22)
    for i in range(2):
        x = w * (0.12 + i * 0.58)
        ctx.rectangle(x, h * 0.14, w * 0.22, h * 0.32)
        ctx.set_source_rgb(*win)
        ctx.fill_preserve()
        ctx.set_source_rgb(1, 1, 1)
        ctx.set_line_width(max(3, w * 0.006))
        ctx.stroke()
        if variant == 1:  # a moon
            ctx.arc(x + w * 0.16, h * 0.22, h * 0.035, 0, 2 * math.pi)
            ctx.set_source_rgb(0.98, 0.95, 0.80)
            ctx.fill()
    ctx.rectangle(w * 0.40, h * 0.30, w * 0.18, h * 0.018)  # a shelf with books
    ctx.set_source_rgb(0.45, 0.30, 0.20)
    ctx.fill()
    for i, c in enumerate(((0.85, 0.35, 0.30), (0.25, 0.55, 0.70), (0.95, 0.75, 0.30), (0.35, 0.65, 0.45))):
        ctx.rectangle(w * (0.41 + i * 0.03), h * 0.22, w * 0.022, h * 0.08)
        ctx.set_source_rgb(*c)
        ctx.fill()
    ctx.arc(w * 0.93, h * 0.62, h * 0.08, 0, 2 * math.pi)  # a plant
    ctx.set_source_rgb(0.30, 0.60, 0.38)
    ctx.fill()
    ctx.rectangle(w * 0.905, h * 0.64, w * 0.05, h * 0.09)
    ctx.set_source_rgb(0.80, 0.45, 0.30)
    ctx.fill()


def _surface(w, h):
    import cairocffi as cairo
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    return s, cairo.Context(s)


def _pixels(surf):
    import numpy as np
    surf.flush()
    w, h = surf.get_width(), surf.get_height()
    return np.frombuffer(surf.get_data(), np.uint8).reshape(h, surf.get_stride() // 4, 4)[:, :w, :].astype(
        np.float32) / 255


def _character(ctx, w, h, pose="idle", t=0.0, facing=1, seated=False, prop=None, x=0.5, design=None):
    """A sample character (like the films draw them) standing on the backdrop, or seated at a desk."""
    from engine import puppet as P, stage as S
    st = P.State(pose=dict(P.POSES.get(pose, P.POSES["idle"])), facing=facing, legs=not seated, emotion="happy")
    st.type_phase = t * 2 * math.pi * 3.2
    st.breath = t * 2
    if prop is not None and not seated:
        st.prop = prop
    s = h * (0.62 if seated else 0.68) / 580
    feet = h * (0.74 if seated else 0.93)
    fy = feet - (235 if seated else 470) * s
    d = design or P.Design(hair="curly", top="hoodie", top_color=(0.85, 0.42, 0.35), glasses=True)
    if seated:
        S.chair(ctx, x * w, feet, 200 * s)
    P.draw(ctx, d, x * w, fy, s, t, st)
    if seated:
        S.desk(ctx, x * w, feet, 0.36 * w)
        S.laptop(ctx, x * w + facing * 45 * s, feet, 175 * s, t, screen="chart")
    return fy, s  # (the face centre's y and the scale)


def _strip(panels, labels, pw, ph):
    """Panels side by side with a small caption under each, as PNG bytes."""
    import io
    from PIL import Image, ImageDraw
    import numpy as np
    out = Image.new("RGB", (pw * len(panels) + 12 * (len(panels) - 1), ph + 34), (24, 26, 34))
    dr = ImageDraw.Draw(out)
    for i, (p, lab) in enumerate(zip(panels, labels)):
        a = (np.clip(p[:, :, [2, 1, 0]], 0, 1) * 255).astype(np.uint8)
        im = Image.fromarray(a).resize((pw, ph), Image.LANCZOS)
        out.paste(im, (i * (pw + 12), 0))
        dr.text((i * (pw + 12) + 8, ph + 8), lab, fill=(230, 230, 230))
    b = io.BytesIO()
    out.save(b, "PNG")
    return b.getvalue()


def _flashes(frames):
    """The most flashes in any one second over these frames (30 a second): a flash is a pair of opposite
    brightness changes of at least 10% in some part of the picture (4x4 regions)."""
    import numpy as np
    if len(frames) < 3:
        return 0
    lum = np.array([[f[:, :, :3].reshape(4, f.shape[0] // 4, 4, f.shape[1] // 4, 3)
                     .mean(axis=(1, 3, 4)).ravel()] for f in frames])[:, 0, :]  # (frames, 16)
    worst = 0
    for r in range(lum.shape[1]):
        trans, ref, direction = [], lum[0, r], 0  # (each a swing of 10% or more against the one before)
        for i in range(1, len(lum)):
            v = lum[i, r]
            if direction == 0 and abs(v - ref) >= 0.10:
                direction, ref = (1 if v > ref else -1), v
                trans.append(i)
            elif direction == 1:
                if v > ref:
                    ref = v
                elif ref - v >= 0.10:
                    direction, ref = -1, v
                    trans.append(i)
            elif direction == -1:
                if v < ref:
                    ref = v
                elif v - ref >= 0.10:
                    direction, ref = 1, v
                    trans.append(i)
        for i in trans:
            worst = max(worst, sum(1 for j in trans if i <= j < i + 30) / 2)
    return worst


def _graphic(name, mod, demo):
    from engine import shows as SH
    SH.DRAW[name] = (lambda m: lambda c, s, u: m.draw(c, s, u))(mod)  # (the engine was loaded before it existed)
    show = dict((demo or {}).get("show") or {}, kind=name)
    W, H = 1280, 720
    panels = []
    for u in (0.0, 0.45, 1.0):
        surf, ctx = _surface(W, H)
        backdrop(ctx, W, H)
        ctx.set_source_rgba(0.04, 0.05, 0.09, 0.55)
        ctx.paint()
        SH.draw(ctx, show, 1.0, u, W, H)
        panels.append(_pixels(surf))
    # it must stay inside its 1600x900 box (the engine cuts nothing off, but the frame's edge does)
    big, bctx = _surface(2000, 1300)
    bctx.translate(200, 200)
    for u in (0.45, 1.0):
        bctx.save()
        mod.draw(bctx, show, u)
        bctx.restore()
    a = _pixels(big)[:, :, 3]
    outside = a.copy()
    outside[200 - 24:1100 + 24, 200 - 24:1800 + 24] = 0
    if (outside > 0.3).sum() > 400:
        return None, "it draws outside its 1600x900 box (that part would be cut off in the film)"
    if a.max() < 0.1 or panels[-1][:, :, :3].std() < 0.03:
        return None, "the graphic draws nothing"
    for f in (-1, 0, 1):  # (missing words must never crash or print None)
        for sh in ({"kind": name}, {"kind": name, "value": "", "label": "", "items": []},
                   {"kind": name, "value": "A much longer value than expected here", "label": "a long label " * 4,
                    "items": ["one very long item text here"] * 6}):
            s2, c2 = _surface(320, 180)
            SH.draw(c2, sh, 1.0, 1.0 if f else 0.5, 320, 180)
    return _strip(panels[1:], ["halfway", "finished"], 960, 540), None


def _gesture(name, mod):
    from engine import puppet as P
    h = mod.HANDS
    for k in ("lx", "ly", "rx", "ry"):
        if not isinstance(h.get(k), (int, float)) or isinstance(h.get(k), bool):
            return None, f"HANDS needs numbers for lx, ly, rx and ry (missing {k})"
    if not all(-150 <= h[k] <= 330 for k in ("lx", "rx")) or not all(-170 <= h[k] <= 340 for k in ("ly", "ry")):
        return None, "the hands are further than an arm can reach (x -150..330, y -170..340)"
    if abs(h.get("tilt", 0)) > 25 or abs(h.get("lean", 0)) > 14:
        return None, "tilt or lean too strong (head -25..25 degrees, body -14..14)"
    if name not in P.POSES:
        P.POSES[name] = {"tilt": 0, "lean": 0, **{c: v for c, v in h.items() if isinstance(v, (int, float))}}
    W, H = 640, 720
    panels = []
    for facing, t in ((1, 0.0), (-1, 0.0), (1, 0.21)):
        surf, ctx = _surface(W, H)
        backdrop(ctx, W, H)
        _character(ctx, W, H, name, t=t, facing=facing)
        panels.append(_pixels(surf))
    return _strip(panels, ["facing right", "facing left", "a moment later"], 480, 540), None


def _effect(name, mod, demo):
    from engine.cartoon import _takes_label
    W, H = 1280, 720
    lab = str((demo or {}).get("label") or "That's me")[:40]
    kw = {"label": lab} if _takes_label(mod) else {}
    base, bctx = _surface(W, H)
    backdrop(bctx, W, H)
    fy, s = _character(bctx, W, H, "explain")
    clean = _pixels(base).copy()
    panels, frames = [], []
    dur = 3.0
    for i in range(int(dur * 30)):  # every frame of a 3-second line
        surf, ctx = _surface(W // 4, H // 4)
        ctx.scale(0.25, 0.25)
        ctx.set_source_surface(base, 0, 0)
        ctx.paint()
        ctx.identity_matrix()
        ctx.save()
        mod.draw(ctx, 10.0 + i / 30, i / (dur * 30 - 1), W // 4, H // 4, **kw)
        ctx.restore()
        frames.append(_pixels(surf)[:176, :320])
    if _flashes(frames) > 3:
        return None, "it flashes more than 3 times a second (not allowed: it can hurt viewers)"
    for u in (0.08, 0.5, 0.92):
        surf, ctx = _surface(W, H)
        ctx.set_source_surface(base, 0, 0)
        ctx.paint()
        ctx.save()
        mod.draw(ctx, 10.0 + u * dur, u, W, H, **kw)
        ctx.restore()
        panels.append(_pixels(surf))
    import numpy as np
    face = (slice(int(fy - 70 * s * 1.2), int(fy + 70 * s * 1.2)), slice(int(W / 2 - 60 * s * 1.2),
                                                                          int(W / 2 + 60 * s * 1.2)))
    if np.abs(panels[1][face][:, :, :3] - clean[face][:, :, :3]).mean() > 0.42:
        return None, "it hides the character's face in the middle of the line (faces must stay readable)"
    return _strip(panels, ["start of line", "middle", "end"], 640, 360), None


def _prop(name, mod):
    import numpy as np
    big, bctx = _surface(400, 400)
    mod.draw(bctx, 200, 200, 1.0, 0.0)
    a = _pixels(big)[:, :, 3]
    ys, xs = np.nonzero(a > 0.3)
    if not len(xs):
        return None, "the prop draws nothing"
    hgt, wid = ys.max() - ys.min(), xs.max() - xs.min()
    if not (35 <= hgt <= 175 and wid <= 230) or abs((ys.max() + ys.min()) / 2 - 200) > 60 or \
            abs((xs.max() + xs.min()) / 2 - 200) > 60:
        return None, (f"at scale 1 it should be about 100 tall, at most 120 wide and centred on (x, y); it is "
                      f"{hgt} tall, {wid} wide, centred {int((xs.max() + xs.min()) / 2 - 200)}, "
                      f"{int((ys.max() + ys.min()) / 2 - 200)} away")
    W, H = 720, 720
    panels = []
    from engine import puppet as P
    hold = "hold_up" if "hold_up" in P.POSES else "phone"
    surf, ctx = _surface(W, H)
    backdrop(ctx, W, H)
    _character(ctx, W, H, hold, prop=lambda c, x, y, k: mod.draw(c, x, y, k, 0.0))
    panels.append(_pixels(surf))
    surf, ctx = _surface(W, H)
    backdrop(ctx, W, H)
    fy, s = _character(ctx, W, H, "type", seated=True)
    from engine import stage as S
    S.soft_shadow(ctx, W * 0.5 - 0.36 * W * 0.36, H * 0.74 + 2, 50 * s, 8 * s, 0.3)
    mod.draw(ctx, W * 0.5 - 0.36 * W * 0.36, H * 0.74 - 40 * s, 0.8 * s, 0.0)
    panels.append(_pixels(surf))
    return _strip(panels, ["in the hand", "on the desk"], 540, 540), None


def _transition(name, mod):
    import numpy as np
    W, H = 640, 360
    scenes = []
    for v in (0, 1):
        s_, c_ = _surface(W, H)
        backdrop(c_, W, H, v)
        _character(c_, W, H, "explain", x=0.35 if v == 0 else 0.65)
        scenes.append(s_)

    def at(u, v):
        surf, ctx = _surface(W, H)
        ctx.set_source_surface(scenes[v], 0, 0)
        ctx.paint()
        ctx.save()
        mod.draw(ctx, u, W, H)
        ctx.restore()
        return _pixels(surf)
    base = [_pixels(s_) for s_ in scenes]
    if np.abs(at(0.0, 0) - base[0])[:, :, :3].mean() > 0.02 or np.abs(at(1.0, 1) - base[1])[:, :, :3].mean() > 0.02:
        return None, "at the very start and end (u = 0 and 1) the transition must draw nothing"
    if np.abs(at(0.5, 0) - at(0.5, 1))[:, :, :3].mean() > 0.03:
        return None, "at u = 0.5 it must cover the whole frame (the cut between the scenes shows)"
    d = getattr(mod, "DURATION", 0.8)
    d = min(1.5, max(0.3, d)) if isinstance(d, (int, float)) else 0.8
    n = max(9, int(d * 30))
    frames = [at(i / (n - 1), 0 if i / (n - 1) < 0.5 else 1)[:352, :] for i in range(n)]
    if _flashes(frames) > 3:
        return None, "it flashes more than 3 times a second (not allowed: it can hurt viewers)"
    us = (0.1, 0.3, 0.5, 0.7, 0.9)
    return _strip([at(u, 0 if u < 0.5 else 1) for u in us], [f"u={u}" for u in us], 384, 216), None


def _sound(name, mod):
    import numpy as np
    a = np.asarray(mod.make(24000, np.random.default_rng(1)), dtype=np.float32).ravel()
    if not (0.1 * 24000 <= a.size <= 3.5 * 24000) or not np.isfinite(a).all() or np.abs(a).max() < 0.05:
        return None, f"sound is not usable (length {a.size / 24000:.2f}s, peak {float(np.abs(a).max()):.2f})"
    pk = float(np.abs(a).max())
    if pk > 1.0:
        return None, f"sound is too loud (peak {pk:.2f}; keep it about 0.5)"
    edge = int(0.004 * 24000)
    if abs(float(a[0])) > 0.05 or abs(float(a[-1])) > 0.05 or np.abs(a[-edge:]).max() > 0.3 * pk:
        return None, "the sound starts or ends abruptly (a click): fade it in and out"
    return None, None


def render(fname, kind, demo):
    """Test renders (or a sound check) of a new feature, found by its file whatever it calls itself inside.
    Returns (png bytes or None, problem or None, (name, kind) found)."""
    from engine import extras
    importlib.invalidate_caches()
    extras._cache = None
    for m in [m for m in sys.modules if m.startswith("engine.extras.") and not m.endswith(".kit")]:
        del sys.modules[m]
    x = _limited(extras.load, 30)
    # find the feature by its file, whatever it calls itself inside (the AI sometimes names them differently)
    found = [(g, n, m) for g, d in x.items() for n, m in d.items() if m.__name__ == f"engine.extras.{fname}"]
    if not found:
        return None, ("the file didn't register a feature: it needs DESCRIBE plus KIND + draw(ctx, show, u), or "
                      "POSE + HANDS, or EFFECT + draw(ctx, t, u, fw, fh), or SOUND + make(sr, rng), or PROP + "
                      "draw(ctx, x, y, scale, t), or TRANSITION + draw(ctx, u, fw, fh)"), None
    group, name, mod = found[0]
    kind = extras.TYPES[group]
    from engine import cartoon_spec  # noqa: F401 (merges built gestures)
    fn = {"graphic": lambda: _graphic(name, mod, demo), "gesture": lambda: _gesture(name, mod),
          "effect": lambda: _effect(name, mod, demo), "prop": lambda: _prop(name, mod),
          "transition": lambda: _transition(name, mod), "sound": lambda: _sound(name, mod)}[kind]
    png, why = _limited(fn, 90)
    if why:
        return None, why, None
    if png:
        p = os.path.join("/tmp", f"build_{name}.png")
        open(p, "wb").write(png)
    return png, None, (name, kind)


# ---------------------------------------------------------------------------------------------- writing it
def example(kind, avoid=""):
    """A real workshop file of this type to learn from (the shortest that isn't trivial)."""
    from engine import extras
    x = extras.load()
    group = extras.GROUP_OF.get(kind)
    best = None
    for g, d in x.items():
        if group and g != group:
            continue
        for n, m in d.items():
            f = getattr(m, "__file__", "")
            if not f or n == avoid:
                continue
            src = open(f, encoding="utf-8").read()
            if 12 <= len(src.splitlines()) and (best is None or len(src) < len(best)):
                best = src
    return best or "# (none of this type yet)"


def guess_type(idea, needs=""):
    """A hint at the feature type from the idea's words (the AI decides)."""
    s = f"{idea} {needs}".lower()
    for kind, words in (("sound", ("sound", "noise", "audio", "ding", "beep", "jingle", "sfx")),
                        ("transition", ("transition", "wipe", "between scenes", "scene change", "cut to")),
                        ("prop", ("prop", "holds", "holding", "object", "on the desk", "in his hand", "in her hand",
                                  "drawer", "mug", "pulls out")),
                        ("gesture", ("gesture", "pose", "arms", "hands", "waves", "nods", "jumps")),
                        ("effect", ("effect", "shake", "zoom", "flash", "overlay", "glitch", "rain", "snow",
                                    "confetti", "vignette", "freeze")),
                        ("graphic", ("graphic", "chart", "card", "counter", "list", "map", "diagram", "receipt",
                                     "sheet", "timer", "bar", "table"))):
        if any(w in s for w in words):
            return kind
    return ""


def attempt(idea, needs, notes=""):
    """One try. Returns (feature dict, None) or (None, why it failed)."""
    from engine import extras, puppet as P
    from engine.extras import kit
    hint = guess_type(idea, needs)
    api = API.format(kit=kit.__doc__.split("\n", 2)[2].strip(),
                     poses=json.dumps({k: P.POSES[k] for k in ("point", "shrug", "type")}),
                     existing="; ".join(f"{extras.TYPES[g]} {n}" for g, d in extras.load().items() for n in sorted(d))
                     or "none yet")
    guide = "\n".join(GUIDE[k] for k in TYPES) if not hint else GUIDE[hint] + "\n(Other types: " + \
        "; ".join(GUIDE[k].split(".")[0] for k in TYPES if k != hint) + ".)"
    r = ai.generate(PROMPT.format(idea=idea, needs=needs or "-", workshop=extras.__doc__, api=api, guide=guide,
                                  hint=f"(It is probably a {hint}.)\n" if hint else "", example=example(hint),
                                  max_lines=MAX_LINES, types=", ".join(TYPES), types_bar="|".join(TYPES))
                    + (f"\n\nYOUR LAST TRY FAILED: {notes}\nFix that." if notes else ""),
                    want_json=True, max_tokens=9000, strong=True)
    if not isinstance(r, dict):
        return None, "no answer"
    if str(r.get("outside_service") or "").strip():
        return {"outside": str(r["outside_service"])[:200]}, None
    name, kind, code = str(r.get("name", "")), str(r.get("type", "")), str(r.get("code", ""))
    path = f"engine/extras/{name}.py"
    why = safe(path, code)
    if why:
        return None, why
    full = os.path.join(ROOT, path)
    open(full, "w", encoding="utf-8").write(code)
    try:
        png, why, got = render(name, kind, r.get("demo"))
        if got:
            name, kind = got
        if not why:
            why = doctor.verify()
        if not why and png:
            v = ai.generate(CHECK.format(idea=idea, kind=kind, how=HOW.get(kind, "")), images=[png],
                            want_json=True, max_tokens=400)
            v = v if isinstance(v, dict) else {}
            if not (v.get("shows_the_idea") is True and v.get("looks_good") is True):
                why = f"the picture check said: {str(v.get('notes', 'no'))[:300]}"
    except Exception as e:
        why = f"{type(e).__name__}: {str(e)[:300]}"
    if why:
        os.remove(full)
        from engine import extras as X
        X._cache = None
        return None, why
    from engine import extras as X
    X._cache = None
    return {"name": name, "type": kind, "path": path,
            "describe": getattr(X.load()[X.GROUP_OF[kind]].get(name), "DESCRIBE", "")}, None


WHERE = {"graphic": "as an animated graphic", "gesture": "as a gesture the characters can make",
         "effect": "as an effect over a line", "sound": "as a sound effect", "prop": "as an object characters can "
         "hold or have on their desk", "transition": "as a way to move between scenes"}


def build(item, today):
    """Builds one needs_build idea (two tries), updating it in place with plain-language notes. Returns the
    feature dict, {"outside": ...} or None."""
    from studio import notify
    feat, why = None, item.get("last_problem", "")  # (yesterday's problem is today's first note)
    for n in range(2):
        try:
            feat, why = attempt(item["idea"], item.get("needs", ""), why)
        except Exception as e:  # (e.g. the free AI is out today: a failed try, the idea stays on the list)
            feat, why = None, f"{type(e).__name__}: {str(e)[:200]}"
        if feat:
            break
        print(f"[builder] try {n + 1} failed: {why}", flush=True)
        item.setdefault("history", []).append({"day": today, "problem": str(why)[:200]})
        item["history"] = item["history"][-6:]
    if feat and feat.get("outside"):
        item["state"] = "needs_key"
        item["note"] = f"Needs a free outside service first: {feat['outside'][:120]}"
        notify.telegram(f"🔑 To do this idea the studio needs a free outside service: {feat['outside']}\nIdea: "
                        f"{item['idea'][:200]}\nIf you sign up (free only), add its key in GitHub → Settings → "
                        "Secrets and tell the studio its name.")
    elif feat:
        item.update(state="built", built=today, feature=feat["name"], type=feat["type"], path=feat["path"])
        item.pop("last_problem", None)
        item["note"] = (f"Built {today} {WHERE.get(feat['type'], '')}: \"{feat['name']}\" - "
                        f"{feat['describe'][:140]} ({feat['path']})")
        notify.telegram(f"🛠 The studio built itself a new {feat['type']}: {feat['name']} - {feat['describe'][:200]}"
                        f"\n(from: {item['idea'][:160]})")
    else:
        item["tries"] = item.get("tries", 0) + 1
        item["last_problem"] = str(why)[:300]
        if item["tries"] >= 2:
            item["state"] = "parked"
            item["note"] = (f"Parked after {item['tries']} days of tries; last problem: {str(why)[:160]}. "
                            "It is tried again if the owner sends /build with it.")
            if item.get("owner"):  # (the owner was told he'd hear back either way)
                notify.telegram(f"⏸ The studio couldn't build your idea safely yet: {item['idea'][:160]}\n"
                                f"Last problem: {str(why)[:200]}\nIt stays listed in 🧭 Plans.")
        else:
            item["note"] = f"Try {item['tries']} failed ({str(why)[:160]}); tried again tomorrow."
    return feat


def main(idea_text=None):
    strategist, pb = playbook()
    today = datetime.date.today().isoformat()
    todo = [x for x in pb.get("needs_build", []) if x.get("state", "open") == "open"]
    if pb.get("built_day") != today:
        pb["built_day"], pb["built_today"] = today, 0
    if idea_text:
        item = {"id": f"OWNER-{today}", "idea": idea_text[:300], "needs": "", "state": "open", "owner": True}
        pb.setdefault("needs_build", []).append(item)
        queue = [item]
    else:
        queue = todo[:max(0, MAX_PER_DAY - pb.get("built_today", 0))]
    if not queue:
        print("[builder] nothing to build today", flush=True)
        strategist.save_playbook(pb)
        return None
    done = []
    for item in queue:
        pb["built_today"] = pb.get("built_today", 0) + 1
        feat = build(item, today)
        if feat and not feat.get("outside"):
            for r in pb.get("rules", []):  # its rule goes back on trial, now that the engine can do it
                if r.get("id") == item.get("id") and r.get("status") == "needs_build":
                    r.update(status="trial", fit="built", uses=[feat["name"]])
            subprocess.run(["git", "add", feat["path"]], cwd=ROOT)
        strategist.save_playbook(pb)  # (after each idea: a later one running out of time loses nothing)
        print(json.dumps(item, indent=1, ensure_ascii=False), flush=True)
        done.append(item)
    return done[0] if idea_text else done


# ---------------------------------------------------------------------------------------------- looking at them
def demo_show(name, mod):
    """A sample show for a workshop graphic (its DEMO if it has one)."""
    d = getattr(mod, "DEMO", None)
    return dict(d) if isinstance(d, dict) else {"value": "$1,200", "label": name.replace("_", " "),
                                                 "items": ["First", "Second", "Third"]}


def sheet(out, groups=None):
    """A contact sheet of the workshop's features (graphics, gestures, effects, props, transitions), for people to
    look at: one tile each, its name under it. Returns the paths written (one sheet per group)."""
    from PIL import Image, ImageDraw
    import io
    from engine import extras, cartoon_spec  # noqa: F401
    x = extras.load()
    paths = []
    for g in groups or ("graphics", "effects", "poses", "props", "transitions"):
        tiles = []
        for n, m in sorted(x[g].items()):
            try:
                png, why = {"graphics": lambda: _graphic(n, m, {"show": demo_show(n, m)}),
                            "poses": lambda: _gesture(n, m), "effects": lambda: _effect(n, m, {}),
                            "props": lambda: _prop(n, m), "transitions": lambda: _transition(n, m)}[g]()
            except Exception as e:
                png, why = None, f"{type(e).__name__}: {e}"
            if png:
                im = Image.open(io.BytesIO(png)).convert("RGB")
                if g == "graphics":  # (the finished picture is enough on a sheet)
                    im = im.crop((im.width // 2 + 6, 0, im.width, im.height))
                tiles.append((n, im))
            else:
                print(f"[builder] {g} {n}: {why}", flush=True)
        if not tiles:
            continue
        tw = 640 if g != "transitions" else 1280
        cols = 3 if g != "transitions" else 1
        th = max(int(im.height * tw / im.width) for _, im in tiles)
        rows = (len(tiles) + cols - 1) // cols
        sh = Image.new("RGB", (cols * tw + (cols + 1) * 10, rows * (th + 36) + 10), (16, 18, 24))
        dr = ImageDraw.Draw(sh)
        for i, (n, im) in enumerate(tiles):
            cx, cy = 10 + (i % cols) * (tw + 10), 10 + (i // cols) * (th + 36)
            sh.paste(im.resize((tw, int(im.height * tw / im.width))), (cx, cy))
            dr.text((cx + 6, cy + th + 8), n, fill=(240, 220, 150))
        p = out if len(groups or ()) == 1 else out.replace(".png", f"_{g}.png")
        sh.save(p)
        paths.append(p)
    return paths


if __name__ == "__main__":
    if sys.argv[1:2] == ["--sheet"]:
        print("\n".join(sheet(sys.argv[2] if len(sys.argv) > 2 else "/tmp/workshop.png")))
    else:
        main(" ".join(sys.argv[1:]) or None)
