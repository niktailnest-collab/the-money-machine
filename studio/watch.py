"""Watches a finished film or Short the way a careful editor does: every single shot, with its sentence and its plan.

python studio/watch.py <slug> film|short VIDEO [OUT.json]
Two looks: a quick one over all shots with the high-volume free vision AI, then a second one with the best free one (told to doubt)
on whatever was reported. Only faults that both saw, or that can be measured, count. The rule book is docs/skills/WATCH_THE_FILM.md.
Leaves {"shots": n, "seen": n, "faults": [{"shot","line","t","kind","what","sure","job","ai"}], "measured": {...}}.
"""
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import ai  # noqa: E402
from studio import doc as D  # noqa: E402
from studio.audit import guide  # noqa: E402

KINDS = ("body", "count", "changed", "clash", "unreadable", "lettering", "label", "wrong", "odd")
BATCH = 1  # shots at once: its sheet and, small, the end of the shot before it (Groq's free vision AI takes little per minute)
STILL = .35  # mean change of brightness (0-255) between two moments of a shot; below this a picture stands completely still


def frame(video, t, wide=1024):
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0, t):.3f}", "-i", video, "-frames:v", "1", "-vf", f"scale={wide}:-2:force_original_aspect_ratio=decrease",
                        "-f", "image2pipe", "-c:v", "mjpeg", "-q:v", "4", "-"], capture_output=True)
    return r.stdout


def grey(jpg):
    import io
    import numpy as np
    from PIL import Image
    return np.asarray(Image.open(io.BytesIO(jpg)).convert("L").resize((160, 160)), dtype="float32")


def plan(sh):
    s = sh.get("show") or {}
    d = {"scene": f"an AI-made scene: {s.get('what')} (people: {'the unnamed stand-in for the founder' if s.get('who') == 'founder' else s.get('who')})", "people": f"{s.get('n')} little paper people",
         "crowd": f"a crowd of paper people, each stands for {s.get('each')}", "money": f"{s.get('n')} coins, each {s.get('each')}", "lost": "coins rolling away: lost money", "bars": "stacks of coins as a chart",
         "card": f"a printed card: {s.get('text')}", "page": "a real web page as evidence", "desk": "the quiet desk"}
    return d.get(s.get("do"), str(s.get("do")))


def over(part, sh, key):
    """Our own text standing over this shot."""
    return [x["s"].replace("|", " ") for x in part.get(key) or [] if min(x["t1"], sh["t1"]) - max(x["t0"], sh["t0"]) > .4]


def shots(part, says):
    out = []
    for n, s in enumerate(part["shots"], 1):
        out.append(dict(shot=n, line=s["line"], t0=s["t0"], t1=s["t1"], said=says.get(s["line"], ""), plan=plan(s), our_text=over(part, s, "words"), source_note=over(part, s, "notes"), job=s["job"], ai=s["kind"] == "ai"))
    return out


def sheet(a, b):
    """Two moments of a shot on one sheet, the earlier one on top (the free vision AIs take only a few pictures at once)."""
    import io
    from PIL import Image
    x, y = (Image.open(io.BytesIO(p)).convert("RGB") for p in (a, b))
    side = x.height > x.width  # (a Short's tall pictures stand next to each other)
    s = Image.new("RGB", (x.width + y.width + 16, x.height) if side else (x.width, x.height + y.height + 16), (255, 0, 255))
    s.paste(x, (0, 0))
    s.paste(y, (x.width + 16, 0) if side else (0, x.height + 16))
    o = io.BytesIO()
    s.thumbnail((1500, 760) if side else (760, 1500))  # (more is refused by the free backup; our smallest text can still be read)
    s.save(o, "JPEG", quality=88)
    return o.getvalue()


def small(p, wide=420):
    import io
    from PIL import Image
    x = Image.open(io.BytesIO(p)).convert("RGB")
    x.thumbnail((wide, wide))
    o = io.BytesIO()
    x.save(o, "JPEG", quality=85)
    return o.getvalue()


def look(batch, pics, doubt=None):
    first = batch[0]["shot"] - 1
    names = [f"shot {first}, its last moment (only to compare with; don't judge it)"] if first in pics else []
    names += [f"shot {s['shot']}: near its start and, across the pink line, near its end" for s in batch]
    info = [{k: s[k] for k in ("shot", "said", "plan", "our_text", "source_note")} for s in batch]
    q = f"""{guide('WATCH_THE_FILM')}

THE PICTURES, in this order: {'; '.join(f'{i + 1} = {n}' for i, n in enumerate(names))}
THE SHOTS: {json.dumps(info, ensure_ascii=False)}
"""
    if doubt:
        q += f"""
A colleague who often sees things that aren't there reported these faults: {json.dumps(doubt, ensure_ascii=False)}
Look again with fresh eyes. For each one decide whether it is REALLY visible and would really bother a viewer.
Return JSON: {{"checked":[{{"shot":n,"kind":"...","real":true or false,"sure":0-10,"what":"what you see, max 20 words"}}]}}"""
    else:
        q += """
Return JSON: {"shots":[{"shot":n,"seen":"what is really in the picture, max 25 words, with the number of people and every word of text you can read","faults":[{"kind":"one of the kinds","what":"max 20 words","sure":0-10}]}]}
One entry for every shot, also when it has no fault."""
    return ai.generate(q, want_json=True, images=([small(pics[first][1])] if first in pics else []) + [sheet(*pics[s["shot"]]) for s in batch], max_tokens=1500, temperature=0, retries=3, job=None if doubt else "bulk")


def measure(sh, pics):
    """What needs no AI: black, empty or completely still shots, and the same picture twice in a row."""
    import numpy as np
    out, last = [], None
    for s in sh:
        a, b = (grey(p) for p in pics[s["shot"]])
        if a.mean() < 6 or (a.std() < 3 and b.std() < 3):
            out.append(dict(s, kind="black", what="the picture is black or empty", sure=10))
        elif s["ai"] and s["t1"] - s["t0"] > 1.5 and float(np.abs(a - b).mean()) < STILL:
            out.append(dict(s, kind="still", what="nothing moves in this scene", sure=10))
        if last is not None and s["ai"] and float(np.abs(last - a).mean()) < 1.5:
            out.append(dict(s, kind="twice", what="the same picture as the shot before", sure=10))
        last = b
    return out


def watch(slug, which, video, second=True, cut=None, doc=None, minutes=None):
    doc = doc or D.load(slug)
    part = (cut or json.load(open(os.path.join(ROOT, "episodes", slug, "cut.json"), encoding="utf-8")))[which]
    says = {x["id"]: x["say"] for x in D.lines(doc) + doc["short"]["lines"]}
    sh = shots(part, says)
    pics = {}
    for s in sh:
        d = s["t1"] - s["t0"]
        pics[s["shot"]] = [frame(video, s["t0"] + max(.3, .3 * d)), frame(video, s["t1"] - max(.15, .12 * d))]
        if not all(pics[s["shot"]]):
            raise RuntimeError(f"no picture could be read at {s['t0']:.1f} s")
    slim = lambda f: {k: f[k] for k in ("shot", "line", "kind", "what", "sure", "job", "ai")} | {"t": round(f["t0"], 1)}  # noqa: E731
    r = inspect(sh, pics, second, minutes)
    return dict(slug=slug, which=which, shots=len(sh), looked_at=len(r["seen"]), by=r["by"], faults=[slim(f) for f in r["real"]], first_look=[slim(f) for f in r["first"]], seen=r["seen"], notes=r["notes"])


def inspect(sh, pics, second=True, minutes=None):
    """The two looks. {"real": faults, "first": what the first look reported, "seen", "by", "notes"}"""
    faults, seen, by, notes = measure(sh, pics), {}, set(), []
    end = time.time() + 60 * minutes if minutes else None  # (outside AIs can be so busy that a film would wait for hours)
    for i in range(0, len(sh), BATCH):
        b = sh[i:i + BATCH]
        if end and time.time() > end:
            notes.append(f"the time for looking was used up at shot {b[0]['shot']}")
            break
        try:
            r = look(b, pics)
        except Exception as e:  # noqa: BLE001 (no eyes free right now: said out loud, never passed over)
            notes.append(f"shots {b[0]['shot']}-{b[-1]['shot']} could not be looked at ({str(e)[:80]})")
            continue
        by.add(ai.last_model)
        for x in (r.get("shots") if isinstance(r, dict) else None) or []:
            s = next((s for s in b if str(s["shot"]) == str(x.get("shot"))), None)
            if not s:
                continue
            seen[s["shot"]] = str(x.get("seen") or "")[:300]
            for f in x.get("faults") or []:
                if isinstance(f, dict) and f.get("kind") in KINDS and float(f.get("sure") or 0) >= 5:
                    faults.append(dict(s, kind=f["kind"], what=str(f.get("what") or "")[:200], sure=float(f["sure"]), first=True))
    doubtful = [f for f in faults if f.get("first")]
    real = [f for f in faults if not f.get("first")]
    if second and doubtful:
        ids = sorted({f["shot"] for f in doubtful})
        for i in range(0, len(ids), BATCH):
            b = [s for s in sh if s["shot"] in ids[i:i + BATCH]]
            say = [{k: f[k] for k in ("shot", "kind", "what")} for f in doubtful if f["shot"] in ids[i:i + BATCH]]
            try:
                r = look(b, pics, doubt=say)
                by.add(ai.last_model)
            except Exception as e:  # noqa: BLE001
                notes.append(f"no second look at shots {ids[i:i + BATCH]} ({str(e)[:80]})")
                real += [f for f in doubtful if f["shot"] in ids[i:i + BATCH] and f["sure"] >= 8]
                continue
            for x in (r.get("checked") if isinstance(r, dict) else None) or []:
                f = next((f for f in doubtful if f["shot"] in ids[i:i + BATCH] and str(f["shot"]) == str(x.get("shot")) and f["kind"] == x.get("kind")), None)
                if f and f not in real and x.get("real") and float(x.get("sure") or 0) >= 6:
                    real.append(dict(f, what=str(x.get("what") or f["what"])[:200], sure=float(x["sure"])))
    return dict(real=sorted(real, key=lambda f: f["shot"]), first=doubtful, seen=seen, by=sorted(x for x in by if x), notes=notes)


def meaning(rep):
    """What the faults mean for the studio: scenes to paint again, our texts to take away, and plain words for the owner."""
    redo, hide, told = set(), [], []
    for f in rep["faults"]:
        told.append(f"{'Short ' if rep['which'] == 'short' else ''}{int(f['t']) // 60}:{int(f['t']) % 60:02d} {f['what']}")
        if f["ai"] and f["kind"] in ("body", "count", "changed", "lettering", "odd", "wrong", "black"):
            redo.add(f["job"])
        if f["kind"] in ("clash", "unreadable", "label"):
            hide.append(dict(which=rep["which"], line=f["line"], kind=f["kind"]))
    if rep["looked_at"] < rep["shots"]:
        told.append(f"{rep['shots'] - rep['looked_at']} of {rep['shots']} shots of the {rep['which']} could not be looked at")
    return redo, hide, told


if __name__ == "__main__":
    R = watch(*sys.argv[1:4])
    if len(sys.argv) > 4:
        json.dump(R, open(sys.argv[4], "w"), indent=1, ensure_ascii=False)
    print(json.dumps({k: v for k, v in R.items() if k != "seen"}, indent=1, ensure_ascii=False))
