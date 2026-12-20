"""The builder: makes the features the studio learns it needs (owner, 20 Dec 2026: "it should have no limits with
what it can do with the videos... we never know the future and what new things might come... it should be free").

When the strategist's rule check finds an idea our engine can't do yet (a new kind of graphic, a gesture, a
full-frame effect, a sound), the idea goes to data/playbook.json "needs_build". Every day this picks the oldest one
and has the free AI write it as a NEW file in engine/extras/ (the workshop: it never edits the core engine). The
feature is only kept when:
  1. the code is safe (no network, files, secrets or other programs - the same limits as the Doctor),
  2. everything still compiles and every test passes (the tests draw every graphic, gesture and effect there is),
  3. it is rendered, and a vision AI looking at the picture agrees it shows the idea and looks right
     (sounds: a real, non-silent, short sound).
Then the rule goes back on trial, the writers see the new feature, and the owner gets a Telegram message.
Two failed tries: the idea is parked and listed in Plans. If an idea needs an outside service, the owner is asked
for a free key instead (never a paid one).

python studio/builder.py            -> build the next idea (at most one a day)
python studio/builder.py "<idea>"   -> build this idea now (the owner's /build command)
"""
import datetime
import importlib
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import ai, doctor  # noqa: E402

PATH = re.compile(r"^engine/extras/[a-z][a-z0-9_]{2,30}\.py$")
IMPORTS_OK = re.compile(r"^\s*(import (math|random|colorsys|numpy as np|numpy|cairocffi as cairo|cairocffi)"
                        r"|from (math|random|engine(\.\w+)?) import [\w, ]+)\s*(#.*)?$")
MAX_LINES = 260
# reaching the system through a module the feature may import (e.g. SH.os.unlink) or through Python's own internals
SNEAKY = re.compile(r"\bos\.|\bsys\.|\bpathlib\b|importlib|__builtins__|__subclasses__|__globals__|__code__|"
                    r"\bcompile\(|\bglobals\(|\bvars\(|\bsetattr\(|\bdelattr\(|\bopen\(")

PROMPT = """You extend an animated YouTube studio's engine. Films are 2D cut-out cartoons drawn in code with cairo
(characters on painted sets, explainer graphics, captions). Build this NEW feature:

IDEA: {idea}
WHAT IT NEEDS: {needs}

Write ONE new Python file for the studio's workshop. How the workshop works:
{workshop}

Helpers you may call (import them INSIDE your functions, e.g. `from engine import shows as SH`):
- engine/shows.py: SH.ease(x), SH.pop(x), SH.card(ctx, x, y, w, h, rgb, r=30), SH.text(ctx, s, x, y, size, rgb,
  stroke=0) (centred text), SH.fit(ctx, s, size, max_width) -> size; colours SH.INK, SH.GOLD, SH.TEAL, SH.RED,
  SH.GREEN, SH.PAPER, SH.NAVY. A graphic draws in a 1600x900 box (0,0 top left); show = {{"kind", "value",
  "label", "items"}} with text from the film's line; u = 0..1 progress (its animation should finish by u=1).
- A gesture is hand targets in body units (x out to the side, y down from the face centre; chin 70, shoulders
  108, belt 300), e.g. {examples}; optional "tilt" (head, degrees) and "lean".
- An effect draws over the whole frame (fw x fh pixels) for the line; keep it short and readable, never hiding
  faces for long, no flashing faster than 3 times a second.
- A sound: make(sr, rng) returns a float numpy array, 0.1-3 seconds, peak about 0.5, no clicks (fade in/out).
Only standard library math/random/colorsys, numpy and cairocffi; no files, network, os, sys or subprocess. Never
draw a real company's logo, a real person or a famous character. At most {max_lines} lines. Make it look good in a
flat, friendly, modern cartoon style.

The file's KIND / POSE / EFFECT / SOUND value must be the same as "name".
Return JSON {{"name": "short_snake_case", "type": "graphic|gesture|effect|sound",
 "code": "the whole file", "demo": {{"show": {{...}}}} for a graphic (a sample show), {{}} otherwise,
 "outside_service": "" or the free outside service this truly can't be done without}}"""

CHECK = """This is a test render of a new feature for an animated YouTube channel.
The feature should be: {idea}
Look at the picture. JSON {{"shows_the_idea": true|false, "looks_good": true|false (clean, readable, not broken,
nothing cut off or garbled), "notes": "what's wrong, if anything"}}"""


def playbook():
    from studio import strategist
    return strategist, strategist.load_playbook()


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
    return None


def render(fname, kind, demo):
    """A test picture (or a sound check). Returns (png bytes or None, problem or None, (name, kind) found)."""
    import cairocffi as cairo
    import numpy as np
    from engine import extras
    importlib.invalidate_caches()
    extras._cache = None
    for m in [m for m in sys.modules if m.startswith("engine.extras.")]:
        del sys.modules[m]
    x = extras.load()
    # find the feature by its file, whatever it calls itself inside (the AI sometimes names them differently)
    found = [(g, n, m) for g, d in x.items() for n, m in d.items() if m.__name__ == f"engine.extras.{fname}"]
    if not found:
        return None, ("the file didn't register a feature: it needs DESCRIBE plus KIND + draw(ctx, show, u), or "
                      "POSE + HANDS, or EFFECT + draw(ctx, t, u, fw, fh), or SOUND + make(sr, rng)"), None
    group, name, mod = found[0]
    kind = {"graphics": "graphic", "poses": "gesture", "effects": "effect", "sounds": "sound"}[group]
    if kind == "sound":
        a = np.asarray(mod.make(24000, np.random.default_rng(1)), dtype=np.float32).ravel()
        if not (0.1 * 24000 <= a.size <= 3.5 * 24000) or not np.isfinite(a).all() or np.abs(a).max() < 0.05:
            return None, f"sound is not usable (length {a.size / 24000:.2f}s, peak {float(np.abs(a).max()):.2f})", None
        return None, None, (name, kind)
    W, H = 1280, 720
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    ctx = cairo.Context(surf)
    ctx.set_source_rgb(0.55, 0.62, 0.70)
    ctx.paint()
    if kind == "graphic":
        from engine import shows as SH
        SH.DRAW[name] = (lambda m: lambda c, s, u: m.draw(c, s, u))(mod)  # (the engine was loaded before it existed)
        ctx.set_source_rgba(0.04, 0.05, 0.09, 0.55)
        ctx.paint()
        SH.draw(ctx, dict((demo or {}).get("show") or {}, kind=name), 1.0, 0.85, W, H)
    else:
        from engine import puppet as P, cartoon_spec  # noqa: F401 (merges built gestures)
        st = P.State()
        if kind == "gesture" and name not in P.POSES:
            h = mod.HANDS if isinstance(mod.HANDS, dict) else {}
            P.POSES[name] = {"tilt": 0, "lean": 0, **{c: v for c, v in h.items() if isinstance(v, (int, float))}}
        if kind == "gesture":
            st.pose = dict(P.POSES[name])
        P.draw(ctx, P.Design(), W * 0.5, H * 0.2, 1.05, 1.0, st)
        if kind == "effect":
            mod.draw(ctx, 1.0, 0.5, W, H)
    surf.flush()
    px = np.frombuffer(surf.get_data(), np.uint8)
    if px.reshape(-1, 4)[:, :3].std() < 6:  # (a blank picture never passes, whatever a vision check says)
        return None, "the test picture is blank: the feature didn't draw anything", None
    p = os.path.join("/tmp", f"build_{name}.png")
    surf.write_to_png(p)
    return open(p, "rb").read(), None, (name, kind)


def attempt(idea, needs, notes=""):
    """One try. Returns (feature dict, None) or (None, why it failed)."""
    from engine import extras, puppet as P
    examples = json.dumps({k: P.POSES[k] for k in ("point", "shrug")})
    r = ai.generate(PROMPT.format(idea=idea, needs=needs or "-", workshop=extras.__doc__, examples=examples,
                                  max_lines=MAX_LINES) + (f"\n\nYOUR LAST TRY FAILED: {notes}\nFix that." if notes else ""),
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
            v = ai.generate(CHECK.format(idea=idea), images=[png], want_json=True, max_tokens=400)
            if not (v.get("shows_the_idea") is True and v.get("looks_good") is True):
                why = f"the picture check said: {str(v.get('notes', 'no'))[:300]}"
    except Exception as e:
        why = f"{type(e).__name__}: {str(e)[:300]}"
    if why:
        os.remove(full)
        return None, why
    from engine import extras as X
    X._cache = None
    return {"name": name, "type": kind, "path": path, "describe": getattr(X.load()[{"graphic": "graphics",
            "gesture": "poses", "effect": "effects", "sound": "sounds"}[kind]].get(name), "DESCRIBE", "")}, None


def main(idea_text=None):
    strategist, pb = playbook()
    today = datetime.date.today().isoformat()
    todo = [x for x in pb.get("needs_build", []) if x.get("state", "open") == "open"]
    if idea_text:
        item = {"id": f"OWNER-{today}", "idea": idea_text[:300], "needs": "", "state": "open", "owner": True}
        pb.setdefault("needs_build", []).append(item)
    elif not todo or pb.get("built_day") == today:
        print("[builder] nothing to build today", flush=True)
        return None
    else:
        item = todo[0]
    pb["built_day"] = today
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
    if feat and feat.get("outside"):
        item["state"] = "needs_key"
        notify.telegram(f"🔑 To do this idea the studio needs a free outside service: {feat['outside']}\nIdea: "
                        f"{item['idea'][:200]}\nIf you sign up (free only), add its key in GitHub → Settings → "
                        "Secrets and tell the studio its name.")
    elif feat:
        item.update(state="built", built=today, feature=feat["name"], path=feat["path"])
        for r in pb["rules"]:  # its rule goes back on trial, now that the engine can do it
            if r.get("id") == item.get("id") and r.get("status") == "needs_build":
                r.update(status="trial", fit="built", uses=[feat["name"]])
        notify.telegram(f"🛠 The studio built itself a new {feat['type']}: {feat['name']} - {feat['describe'][:200]}"
                        f"\n(from: {item['idea'][:160]})")
    else:
        item["tries"] = item.get("tries", 0) + 1
        if item["tries"] >= 2:
            item["state"] = "parked"
            if item.get("owner"):  # (the owner was told he'd hear back either way)
                notify.telegram(f"⏸ The studio couldn't build your idea safely yet: {item['idea'][:160]}\n"
                                f"Last problem: {str(why)[:200]}\nIt stays listed in 🧭 Plans.")
        item["last_problem"] = str(why)[:300]
    strategist.save_playbook(pb)
    if feat and not feat.get("outside"):
        subprocess.run(["git", "add", feat["path"]], cwd=ROOT)
    print(json.dumps(item, indent=1, ensure_ascii=False), flush=True)
    return item


if __name__ == "__main__":
    main(" ".join(sys.argv[1:]) or None)
