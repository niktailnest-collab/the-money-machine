#!/usr/bin/env python3
"""Board (JSON) + narration + archival clips -> finished film.

  python documentary/build.py documentary/boards/base44_sample.json WORK [--stills 1,5,9 | --render]

WORK holds voice/<id>.wav, voice/words.json, clips/*.mp4 and music.wav. Times in a board can be written against the
narration ("N03:investors+0.1" = 0.1 s after that word is spoken, "N03" = the line starts, "N03$" = it ends), so
pictures land on words by construction and stay in sync when a line is re-recorded."""
import json, os, re, shutil, subprocess, sys
import numpy as np, soundfile as sf
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); FPS = 24; SR = 48000
norm = lambda w: re.sub(r"[^a-z0-9]", "", w.lower())


def load(p):
    a, sr = sf.read(p, dtype="float32", always_2d=True)
    if sr != SR:
        n = int(len(a) * SR / sr); x = np.linspace(0, len(a) - 1, n)
        a = np.stack([np.interp(x, np.arange(len(a)), a[:, c]) for c in range(a.shape[1])], 1).astype("float32")
    return a if a.shape[1] == 2 else np.repeat(a[:, :1], 2, 1)


def schedule(board, work):
    words = json.load(open(f"{work}/voice/words.json")); t = board.get("lead", .6); L = {}
    for lid, gap in board["lines"]:
        t += gap; d = sf.info(f"{work}/voice/{lid}.wav").duration
        L[lid] = dict(t=t, end=t + d, words=[(norm(w), t + a, t + b) for w, a, b in words[lid]]); t += d
    return L, t + board.get("tail", 2.0)


def resolver(L):
    def at(x):
        if not isinstance(x, str): return x
        m = re.fullmatch(r"([A-Z]\d+)(\$|:[a-z0-9|]+(?:#\d)?)?([+-][\d.]+)?", x)
        if not m: return x
        ln = L[m[1]]; v = ln["t"]
        if m[2] == "$": v = ln["end"]
        elif m[2]:
            w, _, k = m[2][1:].partition("#"); hits = [a for q, a, _ in ln["words"] if any(q.startswith(o) for o in w.split("|"))]
            if not hits: raise SystemExit(f"{x}: '{w}' is not spoken in {m[1]}: {[q for q, *_ in ln['words']]}")
            v = hits[int(k or 1) - 1]
        return round(v + float(m[3] or 0), 3)
    def walk(o):
        if isinstance(o, dict): return {k: (v if isinstance(v, str) and k in ("s", "k", "v", "prompt", "note", "head", "title") else walk(v)) for k, v in o.items()}
        if isinstance(o, list): return [walk(v) for v in o]
        return at(o)
    return walk


def mix(board, L, dur, work, out):
    n = int(dur * SR); voice = np.zeros((n, 2), "float32")
    for lid, ln in L.items():
        a = load(f"{work}/voice/{lid}.wav"); a *= 10 ** (-19 / 20) / (np.sqrt((a[np.abs(a) > .01] ** 2).mean()) + 1e-9)
        i = int(ln["t"] * SR); a = a[:n - i]; voice[i:i + len(a)] += a
    bus = np.zeros((n, 2), "float32")
    env = np.convolve(np.abs(voice[:, 0]), np.ones(2400) / 2400, "same")[::480]; env = (env > .008).astype("float32")
    k = np.ones(45) / 45; duck = 1 - .62 * np.convolve(env, k, "same"); duck = np.interp(np.arange(n), np.arange(len(duck)) * 480, duck)[:, None]
    for m in board["music"]:
        a = load(f"{work}/music/{m['file']}.wav")[int(m.get("from", 0) * SR):]; i, j = int(m["t0"] * SR), min(n, int(m["t1"] * SR)); a = a[:j - i].copy()
        f = int(m.get("fade", 1.2) * SR); e = np.ones(len(a), "float32"); f = min(f, len(a) // 2); e[:f] = np.linspace(0, 1, f); e[-f:] = np.linspace(1, 0, f)
        bus[i:i + len(a)] += a * e[:, None] * (10 ** (m.get("db", -15) / 20) / (np.sqrt((a ** 2).mean()) + 1e-9))
    bus *= duck.astype("float32")
    for s in board["sfx"]:
        a = load(f"{ROOT}/assets/sfx/{s['f']}.wav")[int(s.get("from", 0) * SR):][:int(s.get("len", 2) * SR)].copy(); a /= np.abs(a).max() + 1e-9
        f = min(int(.08 * SR), len(a) // 3); a[-f:] *= np.linspace(1, 0, f)[:, None]; i = max(0, int(s["at"] * SR)); a = a[:max(0, n - i)]
        bus[i:i + len(a)] += a * 10 ** (s.get("db", -14) / 20)
    sf.write(f"{work}/raw.wav", voice + bus, SR)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{work}/raw.wav", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", str(SR), out], check=True)


def srt(L, texts, out):
    f = lambda t: f"{int(t // 3600):02}:{int(t // 60) % 60:02}:{int(t) % 60:02},{int(t * 1000) % 1000:03}"; k = 1; o = []
    for lid, ln in L.items():
        toks = texts[lid].split(); ws = ln["words"]; sent = []; i0 = 0
        for i, w in enumerate(toks):
            sent.append(w)
            if len(" ".join(sent)) > 38 or w[-1] in ".?!" or i == len(toks) - 1:
                a = ws[min(len(ws) - 1, round(i0 * len(ws) / len(toks)))][1]; b = ws[min(len(ws) - 1, round((i + 1) * len(ws) / len(toks)) - 1)][2]
                o.append(f"{k}\n{f(a)} --> {f(max(b, a + .5))}\n{' '.join(sent)}\n"); k += 1; sent = []; i0 = i + 1
    open(out, "w").write("\n".join(o))


def main():
    bp, work = sys.argv[1:3]; board = json.load(open(bp)); KIT = os.path.join(ROOT, board.get("kit", "documentary")); L, dur = schedule(board, work); board = resolver(L)(board)
    dur = round(dur * FPS) / FPS; sc = board["scenes"]
    FEEDS = () if board.get("kit") else ("number", "ledger", "machine", "split", "plot", "question")  # the sheet slides in over the shot before it
    for a, b in zip(sc, sc[1:]): a.setdefault("t1", round(b["t0"] + (.64 if b["type"] in FEEDS else 0), 3))
    sc[-1]["t1"] = dur
    for m in board["music"]: m["t1"] = min(m.get("t1") or dur, dur)
    p = f"{work}/film"; shutil.rmtree(p, ignore_errors=True); os.makedirs(p)
    for f in ("kit.css", "kit.js", "gsap.min.js"): shutil.copy(f"{KIT}/{f}" if os.path.exists(f"{KIT}/{f}") else f"{HERE}/{f}", p)
    shutil.copytree(f"{KIT}/fonts", f"{p}/fonts"); [shutil.copytree(f"{work}/{x}", f"{p}/{x}") for x in ("img",) if os.path.isdir(f"{work}/{x}")]; shutil.copytree(f"{work}/clips", f"{p}/clips")
    for d in sc:
        for c in d.get("clips", []): c["file"] = "clips/" + c["file"]
        if d.get("clips"):  # clips share the scene; the last one fills whatever is left
            d["clips"][-1]["dur"] = round(d["t1"] - d["t0"] - sum(c["dur"] for c in d["clips"][:-1]), 3)
    for d in sc:  # a clip shorter than its slot would freeze or go black: stop here, not on YouTube
        for c in d.get("clips", []):
            have = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f"{p}/{c['file']}"])) - c.get("from", 0)
            if have + .05 < c["dur"]: raise SystemExit(f"{c['file']} has {have:.2f}s left but its slot needs {c['dur']}s")
    vids = ""  # the renderer prepares exact frames only for videos written in the page, not for ones a script adds
    if board.get("kit"):
        n = 0
        for d in sc:
            t = d["t0"]
            for c in d.get("clips", []):
                vids += f'<video id="vid{n}" class="film clip" src="{c["file"]}" data-start="{t:.3f}" data-duration="{c["dur"]}" data-media-start="{c.get("from", 0)}" muted playsinline preload="auto"></video>'; n += 1; t += c["dur"]
    open(f"{p}/index.html", "w").write(f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=1920, height=1080">
<title>film</title><link rel="stylesheet" href="kit.css"><script src="gsap.min.js"></script></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{dur}" data-fps="{FPS}" data-width="1920" data-height="1080">{vids}</div>
<script>window.BOARD={json.dumps(dict(scenes=sc, duration=dur, score=board.get("score", []), theme=board.get("theme", {})))}</script><script src="kit.js"></script></body></html>""")
    json.dump(dict(id="film", name="film"), open(f"{p}/meta.json", "w")); json.dump({}, open(f"{p}/hyperframes.json", "w"))
    print("duration", dur, {k: round(v["t"], 2) for k, v in L.items()})
    if "--audio" in sys.argv or "--render" in sys.argv: mix(board, L, dur, work, f"{work}/mix.wav"); srt(L, board["texts"], f"{work}/film.srt")
    hf = os.environ.get("HYPERFRAMES", "npx hyperframes").split(); env = dict(os.environ, HYPERFRAMES_NO_TELEMETRY="1")
    if "--render" in sys.argv:
        subprocess.run(hf + ["render", os.path.abspath(p), "-o", os.path.abspath(f"{work}/picture.mp4"), "-f", str(FPS), "-q", "looks", "--quiet"], check=True, env=env)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{work}/picture.mp4", "-i", f"{work}/mix.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", "-shortest", f"{work}/film.mp4"], check=True)


if __name__ == "__main__": main()
