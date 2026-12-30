"""Shot plan + recorded voice -> film.json: every shot with its times, its words and its pictures.

python reel/film.py <slug> ASSETS_DIR PICTURES_DIR OUT_DIR [--short]
  the plan: episodes/<slug>/reel/plan.json (short: short_plan.json)   ASSETS_DIR: voice.json, pages/   PICTURES_DIR: scenes/ moves/ clips/
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from studio import doc as D  # noqa: E402
from studio.doc_plan import LEAD, captions, every_word  # noqa: E402

FPS, TAIL, MIN = 30, 2.6, 1.0
norm = lambda w: re.sub(r"[^a-z0-9$%]", "", w.lower())


def find(words, q, a):
    """When a cue is spoken: a number is seconds after the line starts, words are looked up (word#2 = the second time)."""
    if isinstance(q, (int, float)):
        return a + q
    k, _, n = str(q).partition("#")
    parts, n = [norm(x) for x in k.split() if norm(x)], int(n or 1)
    ws = [(norm(w), x) for w, x in words]
    for j in range(len(ws)):
        if parts and all(j + m < len(ws) and ws[j + m][0] == p for m, p in enumerate(parts)):
            n -= 1
            if n == 0:
                return ws[j][1]
    return None


def frames_of(src, out, rate=24, wide=1920):
    """A clip as numbered pictures: the browser can then show exactly the right one for every frame of the film."""
    if not os.path.isdir(out) or not os.listdir(out):
        os.makedirs(out, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vf", f"fps={rate},scale={wide}:-2:flags=lanczos,unsharp=5:5:.5", "-q:v", "3", os.path.join(out, "%04d.jpg")], check=True)
    return [os.path.join(out, x) for x in sorted(os.listdir(out))]


def picture(a, pics, assets, out, bad):
    """Names in the plan become files. A picture that isn't there is reported and never replaced by an unrelated one."""
    for key, places in (("clip", ("moves/%s.mp4", "clips/%s.mp4")), ("still", ("scenes/%s.png", "stills/%s.jpg"))):
        if key in a:
            src = next((p for p in (os.path.join(pics, x % a[key]) for x in places) if os.path.exists(p)), None)
            if not src:
                bad.append(f"picture {a[key]} is missing")
                return False
            if key == "clip":
                a["frames"] = ["file://" + f for f in frames_of(src, os.path.join(out, "frames", a[key]))]
            else:
                f = os.path.join(out, "frames", a[key] + ".jpg")
                if not os.path.exists(f):
                    os.makedirs(os.path.dirname(f), exist_ok=True)
                    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vf", "scale='if(gt(iw,ih),2200,1290)':-2:flags=lanczos,unsharp=5:5:.5", "-q:v", "2", f], check=True)
                a["frames"] = ["file://" + f]
    if "page" in a:
        f = os.path.join(assets, "pages", a["page"] + ".png")
        if not os.path.exists(f):
            bad.append(f"page {a['page']} is missing")
            return False
        a["src"] = "file://" + os.path.abspath(f)
    return True


def pops(T, total, lead, longest=15):
    """Two or three words at a time, each with its moment: most people watch Shorts without sound."""
    out = []
    for t in T:
        cur = []
        for i, (w, x) in enumerate(t["words"]):
            nxt = t["words"][i + 1][0] if i + 1 < len(t["words"]) else ""
            cur.append((w, x + lead))
            if not nxt or re.search(r"[.!?,;:]$", w) or len(cur) >= 3 or len(" ".join(c[0] for c in cur)) + len(nxt) + 1 > longest:
                out.append(dict(s=" ".join(c[0] for c in cur), t0=max(0, cur[0][1] - .04), at=[round(c[1] - .03, 3) for c in cur], big=1))
                cur = []
    for a, b in zip(out, out[1:] + [None]):
        a["t1"] = b["t0"] if b and b["t0"] - a["t0"] < 2.2 else min(total, a["t0"] + 2.2 if b else total)
    return out


def assemble(slug, assets, pics, out, short=False):
    doc = D.load(slug)
    P = json.load(open(os.path.join(ROOT, "episodes", slug, "reel", "short_plan.json" if short else "plan.json"), encoding="utf-8"))
    V = json.load(open(os.path.join(assets, "short.json" if short else "voice.json")))
    lines = doc["short"]["lines"] if short else [x for c in doc["chapters"] for x in c["lines"]]
    by = {x["id"]: x for x in lines}
    T = [every_word(t, by[t["id"]]["say"]) for t in V["lines"]]
    lead = .12 if short else LEAD
    total = round((T[-1]["t1"] + lead + (.9 if short else TAIL)) * FPS) / FPS
    S, bad = [], []
    for n, t in enumerate(T):
        a = 0.0 if n == 0 else t["t0"] + lead - .14
        b = total if n + 1 == len(T) else T[n + 1]["t0"] + lead - .14
        ws = [[w, round(x + lead, 3)] for w, x in t["words"]]
        shots = P["lines"].get(t["id"], [])
        if not shots:  # the picture before goes on through this line
            if S:
                S[-1]["t1"], S[-1]["words"] = b, S[-1]["words"] + ws
                S[-1]["also"] = S[-1].get("also", []) + [t["id"]]
            continue
        cuts = []
        for k, s in enumerate(shots):
            at = a if k == 0 else find(ws, s.get("on"), a)
            at = at if at is not None else a + (b - a) * k / len(shots)
            if k == 0 and "on" in s and S:  # the picture before stays until this word
                w = find(ws, s["on"], a)
                at = min(max(a - .6, (w if w is not None else a) - (0 if isinstance(s["on"], (int, float)) else .1)), b - MIN * len(shots))
                S[-1]["t1"], S[-1]["words"] = at, S[-1]["words"] + [x for x in ws if x[1] < at]
            elif k:
                at -= .1
            cuts.append(at)
        for k in range(1, len(cuts)):
            cuts[k] = min(max(cuts[k], cuts[k - 1] + MIN), b - MIN * (len(cuts) - k))
        for k, s in enumerate(shots):
            e = cuts[k + 1] if k + 1 < len(cuts) else b
            x = json.loads(json.dumps(s))
            x.setdefault("a", {})
            if not picture(x["a"], pics, assets, out, bad):  # say it in words rather than show something that isn't there
                x["do"], x["a"] = "say", dict(text=short_words(t, cuts[k], e, lead))
            S.append(dict(x, line=t["id"], t0=cuts[k], t1=e, words=ws, mode=x.get("mode", "light"), fallback=short_words(t, cuts[k], e, lead)))
    for p, q in zip(S, S[1:]):
        p["t1"] = q["t0"] = round(q["t0"] * FPS) / FPS
    S[-1]["t1"] = total
    fx = D.facts_of(json.load(open(os.path.join(ROOT, "episodes", slug, "research.json"), encoding="utf-8")))
    notes, last = [], ("", -99)
    if not short:
        for s in S:
            if s["do"] == "page":
                u = next((v for k, v in pages(assets).items() if k == s["a"].get("page")), {})
                host = re.sub(r"^www\.", "", (re.match(r"https?://([^/]+)", u.get("url", "")) or [0, ""])[1])
                nt = "Source: " + next((v for k, v in D.SITES.items() if host.endswith(k)), host)
            else:
                nt = "" if s["do"] == "clip" else D.note_for(by[s["line"]], fx) or ""  # (a made picture is not evidence)
            if nt.startswith("Source") and not (nt == last[0] and s["t0"] - last[1] < 30) and s["t1"] - s["t0"] > 1.4:
                notes.append(dict(s=nt.replace("'", "’"), t0=s["t0"] + .3, t1=s["t1"] - .1, right=s["do"] == "page"))
                last = (nt, s["t1"])
    caps = [dict(c, s=c["s"].replace("|", " ")) for c in captions([dict(t, t1=t["t1"]) for t in T], total)] if short else []
    big = short and all(s["do"] == "clip" and s["a"].get("pure") for s in S)
    if big:  # painted pictures: the words are the only writing, large, two or three at a time, the spoken one in colour
        caps = pops(T, total, lead)
    elif short:  # (captions() counts with the film's lead)
        for c in caps:
            c["t0"], c["t1"] = max(0, c["t0"] - LEAD + lead), c["t1"] - LEAD + lead
    film = dict(slug=slug, size=[1080, 1920] if short else [1920, 1080], fps=FPS, lead=lead, total=total, world=P["world"], shots=S, notes=notes, captions=caps,
                score=P.get("score", {}), chapters=[dict(id=c["id"], title=c["title"], t=next((s["t0"] for s in S if s["line"][0] == c["id"]), 0)) for c in doc["chapters"]] if not short else [], missing=bad)
    os.makedirs(out, exist_ok=True)
    f = os.path.join(out, "short.json" if short else "film.json")
    json.dump(film, open(f, "w"), indent=1)
    kinds = [s["do"] for s in S]
    print(f"[film] {total:.1f} s, {len(S)} shots, {len(set(kinds))} kinds of picture, longest {max(s['t1'] - s['t0'] for s in S):.1f} s" + (f"; MISSING: {bad}" if bad else ""))
    return film


_pages = {}


def pages(assets):
    if assets not in _pages:
        p = os.path.join(assets, "pages", "pages.json")
        _pages[assets] = json.load(open(p)) if os.path.exists(p) else {}
    return _pages[assets]


def short_words(t, a, b, lead):
    ws = [w for w, x in t["words"] if a - .2 <= x + lead < b]
    return " ".join(ws[:7])


if __name__ == "__main__":
    p = [x for x in sys.argv[1:] if not x.startswith("--")]
    assemble(p[0], os.path.abspath(p[1]), os.path.abspath(p[2]), os.path.abspath(p[3]), "--short" in sys.argv)
