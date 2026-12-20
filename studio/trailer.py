"""The film's Short (1080x1920). Drawn films: its own little film from its own script (storyboard "short",
build_story); a trailer cut from the finished film (storyboard "trailer", build) is only the fallback, and drawn
films get no extra clips. Older films: the cut trailer plus any extra Shorts in the "shorts" list.

python studio/trailer.py <slug> <film_dir> <out_dir> [all]     (all: also every Short in the "shorts" list)

<film_dir> holds clean_no_text.mp4, mix.wav and timeline.json from a film release (film-<slug>-N).
Storyboard "trailer": {"hook": top text for the first seconds, "end": closing card text (optional),
                       "segments": [[[line ids], "call" | "crop" | "full", crop centre 0-1, overlay title or null]]}
Segments play in the order given, with the film's own mixed sound, big captions and a "full story" end card.
"""
import json
import os
import sys

import cv2
import numpy as np
import soundfile as sf
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "engine"))
from studio import storyboard as SB  # noqa: E402
from shorts import FPS, H, SR, Writer, caption_groups, draw_caption, draw_hook, end_card, face_cx, finish, place  # noqa: E402
from ep1 import score, sfx  # noqa: E402


MAX_S = 58.0


def build(slug, film_dir, out_dir, spec=None, name="trailer_short"):
    """spec: a trailer-style section (hook, end, segments); default the storyboard's "trailer"."""
    sb = SB.load(slug)
    tr = spec or sb["trailer"]
    lines = {l["id"]: l for l in sb["lines"]}
    tl = json.load(open(os.path.join(film_dir, "timeline.json")))
    lt = {l[0]: (l[1], l[2]) for b in tl for l in b["lines"]}
    mixl, sr = sf.read(os.path.join(film_dir, "mix.wav"), dtype="float32")
    cap = cv2.VideoCapture(os.path.join(film_dir, "clean_no_text.mp4"))
    bar = int(1080 * 0.09)
    pos = {"i": -10}

    def frame_at(t):
        i = int(round(t * FPS))
        if i != pos["i"] + 1:  # seek only when jumping to a new segment
            cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        pos["i"] = i
        ok, f = cap.read()
        f = cv2.cvtColor(f, cv2.COLOR_BGR2RGB)[bar:1080 - bar]
        return f.astype(np.float32) / 255

    probe = cv2.VideoCapture(os.path.join(film_dir, "clean_no_text.mp4"))
    director = None
    if sb.get("style") == "cartoon":
        try:
            director = cartoon_director(sb, tl, mixl, sr, {i for seg in tr["segments"] for i in seg[0]})
        except (ImportError, OSError) as e:  # (no cairo on this machine: cut from the film's own picture instead)
            print(f"[trailer] can't draw the cartoon here ({e}): cropping the film's picture", flush=True)

    def track(s, e, cx0):
        """Follow the main face through a segment (the film's camera moves, so the face moves): smoothed centres."""
        ts = np.arange(s, e, 0.4)
        found = []
        for t in ts:
            probe.set(cv2.CAP_PROP_POS_FRAMES, int(round(t * FPS)))
            ok, f = probe.read()
            c = face_cx(cv2.cvtColor(f, cv2.COLOR_BGR2RGB)[bar:1080 - bar].astype(np.float32) / 255) if ok else None
            found.append(c)
        if sum(c is not None for c in found) < max(1, len(found) // 3):
            return None  # no clear face to follow: the segment is shown square instead of cut to a sliver
        last = next(c for c in found if c is not None)
        vals = []
        for c in found:
            last = c if c is not None else last
            vals.append(last)
        k = np.ones(3) / 3  # smooth, so the window glides instead of jumping
        vals = np.convolve(np.pad(vals, 1, mode="edge"), k, mode="valid")
        return lambda t: float(np.interp(t, ts, vals))

    # a segment's line ids play as runs of lines that follow each other in the film - never everything between
    # its first and last id (17 Dec 2026: "A10, A17, A20, A21" became 12 lines, and the trailer ran 4:55)
    order = {l["id"]: i for i, l in enumerate(sb["lines"])}
    pieces = []
    for ids, mode, cx, ttl in tr["segments"]:
        ids = [i for i in ids if i in lt and i in order]
        run = []
        for i in ids:
            if run and order[i] != order[run[-1]] + 1:
                pieces.append((run, mode, cx, ttl))
                run = []
            run.append(i)
        if run:
            pieces.append((run, mode, cx, ttl))
    plan, t = [], 0.0
    for ids, mode, cx, ttl in pieces:
        s, e = lt[ids[0]][0] - 0.12, lt[ids[-1]][1] + 0.15  # stop before the film fades to its next scene
        if t + (e - s) > MAX_S:  # a Short stays short: whole lines only, about a minute at most
            while len(ids) > 1 and t + (lt[ids[-1]][1] + 0.15 - s) > MAX_S:
                ids = ids[:-1]
            e = lt[ids[-1]][1] + 0.15
            if t + (e - s) > MAX_S:
                break
        if director is not None:  # drawn films are drawn again, upright, following whoever speaks
            mode = "cartoon"
        cxf = track(s, e, cx) if mode == "crop" else (lambda t, c=cx: c)
        if cxf is None:
            mode, cxf = "square", (lambda t: 0.5)
        plan.append(((s, e), mode, cxf, ttl, ids, t))
        t += e - s
    if not plan:
        raise SystemExit("[trailer] no usable segments")
    end_t, total = t, t + 2.2
    print(f"[trailer] {slug}: {total:.1f}s", flush=True)
    subs = []
    for (s, e), mode, cx, ttl, ids, t0 in plan:
        for lid in ids:
            vs, ve = lt[lid]
            for a, b, x in caption_groups(lines[lid].get("sub") or lines[lid]["text"], vs - s, ve - s):
                subs.append((t0 + a, t0 + b, x, lines[lid]["spk"] != "narr", mode,
                             (sb["chars"].get(lines[lid]["spk"]) or {}).get("name", "")))
    tmp = os.path.join(out_dir, "_t")
    os.makedirs(tmp, exist_ok=True)
    silent = os.path.join(tmp, "t.mp4")
    wr = Writer(silent)
    last = None
    for fi in range(int(total * FPS)):
        tt = fi / FPS
        (s, e), mode, cx, ttl, ids, t0 = next((p for p in reversed(plan) if p[5] <= tt), plan[0])
        if tt >= end_t:
            img = end_card(last, tr.get("end", "Full story on our channel"), "Money & Machines")
        else:
            if mode == "cartoon":
                last = director.frame(s + (tt - t0), vertical=True).astype(np.float32) / 255
            else:
                last = place(frame_at(s + (tt - t0)), mode, cx(s + (tt - t0)))
            img = Image.fromarray((np.clip(last, 0, 1) * 255).astype(np.uint8))
            if tt < 3.5:
                draw_hook(img, tr["hook"], min(1, (3.5 - tt) / 0.4))
            elif ttl:
                draw_hook(img, ttl)
            for a, b, x, is_char, m, who in subs:
                if a <= tt < b:
                    y = H * 0.875 if m == "call" else H * 0.745 if m == "square" else H * 0.80 if m == "cartoon" \
                        else H * 0.70
                    if who:  # who is speaking, always (owner: "I can't tell who is talking")
                        from PIL import ImageDraw
                        from shorts import FONT_B, font
                        d, f = ImageDraw.Draw(img), font(FONT_B, 44)
                        tw = d.textlength(who.upper(), font=f)
                        d.text(((1080 - tw) / 2, y - 62), who.upper(), font=f, fill=(255, 200, 90),
                               stroke_width=5, stroke_fill=(10, 8, 12))
                    draw_caption(img, x, (255, 214, 150) if is_char else (255, 255, 255), y=y)
        wr.write(img)
    wr.close()
    N = int(total * SR)
    mix = np.zeros((N, 2), np.float32)
    bed = score([{"mood": "hype", "t0": 0, "t1": total}], total)[:N] * 0.22
    for (s, e), mode, cx, ttl, ids, t0 in plan:
        st = int(t0 * SR)
        seg = mixl[int(s * sr): int(e * sr)]
        if sr != SR:
            seg = cv2.resize(seg, (2, int(len(seg) * SR / sr)))
        n = min(len(seg), N - st)
        fade = np.minimum(1, np.minimum(np.arange(n), np.arange(n)[::-1]) / (0.06 * SR))[:, None]
        mix[st:st + n] += seg[:n] * fade
        bed[st:st + n] *= 0.35
    mix += bed
    pop = sfx("pop", np.random.default_rng(1))
    s = int(end_t * SR)
    mix[s:s + len(pop)] += pop[: N - s, None]
    out = os.path.join(out_dir, f"{sb['film']}_{name}.mp4")
    finish(silent, mix, out)
    # what was said and shown when, so the weekly learner can see where Short viewers swiped away
    json.dump({"hook": short["hook"], "end": short.get("end"), "total": total,
               "lines": [{"id": lid, "t0": round(vs, 2), "t1": round(ve, 2), "spk": lines[lid]["spk"],
                          "sub": lines[lid].get("sub") or lines[lid]["text"],
                          "show": ((b.get("scene") or {}).get("shows") or {}).get(lid, {}).get("kind")}
                         for b in beats for lid, vs, ve in b["lines"]]},
              open(os.path.join(out_dir, "short_timeline.json"), "w"), indent=1, ensure_ascii=False)
    print(f"[trailer] done {out}", flush=True)
    return out


def cartoon_director(sb, tl, mix, sr, want=None):
    """The film's scenes again, for an upright drawing (engine/cartoon.py). Mouth shapes come from the film's
    sound with Rhubarb (tools/rhubarb), or a talking rhythm when it isn't there."""
    import subprocess
    import tempfile
    from engine.cartoon import Director, rough_cues, set_picture
    kdir = os.environ.get("KDIR", os.path.join(ROOT, "out", "k", "out"))
    pick = json.load(open(os.path.join(ROOT, "episodes", sb["slug"], "pick.json")))
    paths = {}
    for sid, s in sb["shots"].items():  # (the same picture the film used, even when the picked take is missing)
        p = set_picture(kdir, sid, pick.get(sid, {}).get("take", 0)) if s.get("set") else None
        if p:
            paths[sid] = p
    if not paths:  # the Kaggle sets aren't here (e.g. a later Shorts job): drawing would give black frames
        print(f"[trailer] no set pictures in {kdir}: cropping the film's picture instead", flush=True)
        return None
    beats = [dict(b, scene=sb["beats"][i].get("scene")) for i, b in enumerate(tl) if i < len(sb["beats"])]
    rh = os.environ.get("RHUBARB", os.path.join(ROOT, "tools", "rhubarb", "rhubarb"))
    spk = {l["id"]: l for l in sb["lines"]}
    cues = {}
    tmp = tempfile.mkdtemp()
    for b in beats:
        for lid, vs, ve in b["lines"]:
            if spk[lid]["spk"] == "narr" or (want is not None and lid not in want):
                continue
            got = []
            if os.path.exists(rh):
                w = os.path.join(tmp, f"{lid}.wav")
                a = mix[int(vs * sr):int(ve * sr)]
                sf.write(w, a.mean(axis=1) if a.ndim > 1 else a, sr)
                open(w + ".txt", "w").write(spk[lid]["text"])
                r = subprocess.run([rh, "-f", "json", "-d", w + ".txt", "-r", "phonetic", w], capture_output=True,
                                   text=True)
                if r.returncode == 0:
                    got = json.loads(r.stdout)["mouthCues"]
            cues[lid] = got or rough_cues(ve - vs, seed=len(lid))
    return Director(sb, beats, paths, cues)


def story_voices(sb, kdir):
    """The Short's own voiced lines {id: samples at SR}, or None if any is missing."""
    import difflib
    import re
    out = {}
    try:  # what the speech check heard in each recording (kaggle/film/run.py): an OLD recording of a line whose
        qc = json.load(open(os.path.join(kdir, "voice", "qc.json")))  # words changed must never be used
    except (OSError, ValueError):
        qc = {}
    words = lambda t: " ".join(re.findall(r"[a-z0-9]+", str(t or "").lower()))  # noqa: E731
    for l in (sb.get("short") or {}).get("lines", []):
        p = os.path.join(kdir, "voice", f"{l['id']}.wav")
        if not os.path.exists(p):
            return None
        heard = (qc.get(l["id"]) or {}).get("heard") if isinstance(qc.get(l["id"]), dict) else None
        if heard and max(difflib.SequenceMatcher(None, words(heard), words(l.get(k))).ratio()
                         for k in ("text", "sub")) < 0.5:  # (spoken words or the caption: "$22,000" either way)
            print(f"[trailer] {l['id']}: its recording says other words (an older version of the line)", flush=True)
            return None
        a, sr = sf.read(p, dtype="float32")
        a = a.mean(axis=1) if a.ndim > 1 else a
        if sr != SR:
            a = cv2.resize(a[:, None], (1, int(len(a) * SR / sr)))[:, 0]
        out[l["id"]] = a
    return out or None


def build_story(slug, out_dir, kdir=None, name="trailer_short"):
    """The Short as its own little film (storyboard "short": its own lines, voiced, drawn upright on the film's sets
    with its graphics; studio/short_plan.py write_story). None when it can't be made here (no script, voices or
    cairo): then the Short is cut from the film instead."""
    import subprocess
    import tempfile
    sb = SB.load(slug)
    short = sb.get("short")
    kdir = kdir or os.environ.get("KDIR", os.path.join(ROOT, "out", "k", "out"))
    if not isinstance(short, dict) or not short.get("lines") or sb.get("style") != "cartoon":
        return None
    voices = story_voices(sb, kdir)
    if not voices:
        print("[trailer] the Short's own lines aren't voiced here: cutting it from the film", flush=True)
        return None
    try:
        from engine.cartoon import Director, rough_cues, set_picture
    except (ImportError, OSError) as e:
        print(f"[trailer] can't draw here ({e}): cutting the Short from the film", flush=True)
        return None
    pick = json.load(open(os.path.join(ROOT, "episodes", slug, "pick.json")))
    paths = {sid: p for sid in sb["shots"] for p in [set_picture(kdir, sid, pick.get(sid, {}).get("take", 0))] if p}
    lines = {l["id"]: l for l in short["lines"]}
    beats, t = [], 0.7
    for b in short["beats"]:
        bt = {"lines": [], "shots": b["shots"], "scene": b.get("scene"), "mood": b.get("mood", "hype"), "t0": t}
        for lid in b["lines"]:
            d = len(voices[lid]) / SR
            bt["lines"].append((lid, t, t + d))
            t += d + 0.28
        bt["t1"] = t
        beats.append(bt)
    end_t = t + 0.3
    total = end_t + 2.4
    rh = os.environ.get("RHUBARB", os.path.join(ROOT, "tools", "rhubarb", "rhubarb"))
    cues, tmp = {}, tempfile.mkdtemp()
    for b in beats:
        for lid, vs, ve in b["lines"]:
            if lines[lid]["spk"] == "narr":
                continue
            got = []
            if os.path.exists(rh):
                w = os.path.join(tmp, f"{lid}.wav")
                sf.write(w, voices[lid], SR)
                open(w + ".txt", "w").write(lines[lid]["text"])
                r = subprocess.run([rh, "-f", "json", "-d", w + ".txt", "-r", "phonetic", w], capture_output=True,
                                   text=True)
                if r.returncode == 0:
                    got = json.loads(r.stdout)["mouthCues"]
            cues[lid] = got or rough_cues(ve - vs, seed=len(lid))
    director = Director(dict(sb, lines=short["lines"]), beats, paths, cues)
    print(f"[trailer] {slug}: its own Short, {total:.1f}s", flush=True)
    subs = []
    for b in beats:
        for lid, vs, ve in b["lines"]:
            for a, c, x in caption_groups(lines[lid].get("sub") or lines[lid]["text"], vs, ve):
                subs.append((a, c, x, lines[lid]["spk"] != "narr",
                             (sb["chars"].get(lines[lid]["spk"]) or {}).get("name", "")))
    os.makedirs(os.path.join(out_dir, "_t"), exist_ok=True)
    silent = os.path.join(out_dir, "_t", "story.mp4")
    wr, last = Writer(silent), None
    from PIL import ImageDraw
    from shorts import FONT_B, font
    for fi in range(int(total * FPS)):
        tt = fi / FPS
        if tt >= end_t:
            img = end_card(last, short.get("end") or "Full story on our channel", "Money & Machines")
        else:
            last = director.frame(min(tt, end_t - 0.05), vertical=True).astype(np.float32) / 255
            img = Image.fromarray((np.clip(last, 0, 1) * 255).astype(np.uint8))
            if tt < 3.2:
                draw_hook(img, short["hook"], min(1, (3.2 - tt) / 0.4))
            for a, c, x, is_char, who in subs:
                if a <= tt < c:
                    y = H * 0.80
                    if who:  # who is speaking, always
                        d, f = ImageDraw.Draw(img), font(FONT_B, 44)
                        tw = d.textlength(who.upper(), font=f)
                        d.text(((1080 - tw) / 2, y - 62), who.upper(), font=f, fill=(255, 200, 90),
                               stroke_width=5, stroke_fill=(10, 8, 12))
                    draw_caption(img, x, (255, 214, 150) if is_char else (255, 255, 255), y=y)
        wr.write(img)
    wr.close()
    N = int(total * SR)
    mix = np.zeros((N, 2), np.float32)
    bed = score([{"mood": "hype", "t0": 0, "t1": total}], total)[:N] * 0.2
    rng = np.random.default_rng(len(slug))
    for b in beats:
        for lid, vs, ve in b["lines"]:
            st = int(vs * SR)
            n = min(len(voices[lid]), N - st)
            mix[st:st + n] += voices[lid][:n, None]
            bed[st:st + n] *= 0.4
    for at, kind in director.events():  # a sound for every graphic
        try:
            from engine import style
            fx = sfx(kind, rng) * style.of(sb)["sfx_level"] * 0.85
        except Exception:
            continue
        st = int(at * SR)
        n = min(len(fx), N - st)
        if n > 0:
            mix[st:st + n] += (fx[:n, None] if fx.ndim == 1 else fx[:n])
    mix += bed
    pop = sfx("pop", np.random.default_rng(1))
    s = int(end_t * SR)
    mix[s:s + len(pop)] += pop[: N - s, None]
    out = os.path.join(out_dir, f"{sb['film']}_{name}.mp4")
    finish(silent, mix, out)
    print(f"[trailer] done {out}", flush=True)
    return out


def build_all(slug, film_dir, out_dir):
    """The trailer (its own little film when it has one, else cut from the film) plus every extra Short in the
    storyboard's "shorts" list -> <film>_short_N.mp4."""
    sb = SB.load(slug)
    outs = []
    own = None
    try:
        own = build_story(slug, out_dir)
    except Exception as e:  # (never lose the Short: the cut-from-the-film one is made instead)
        print(f"[trailer] its own Short failed: {type(e).__name__} {e}", flush=True)
    if own:
        outs.append(own)
    elif isinstance(sb.get("trailer"), dict):
        outs.append(build(slug, film_dir, out_dir))
    if outs:  # which Short this is (its own script, or the fallback cut from the film): the upload titles it by it
        open(os.path.join(out_dir, "short_source.txt"), "w").write("own\n" if own else "cut\n")
    if sb.get("style") == "cartoon":  # (owner, 19 Dec 2026: no extra clips cut from a drawn film)
        return outs
    for i, spec in enumerate(sb.get("shorts") or [], 1):
        try:
            outs.append(build(slug, film_dir, out_dir, spec, f"short_{i}"))
        except Exception as e:  # one broken Short must not stop the others
            print(f"[trailer] short {i} failed: {type(e).__name__} {e}", flush=True)
    return outs


if __name__ == "__main__":
    if len(sys.argv) > 4 and sys.argv[4] == "extra":  # only the extra Short(s), not the trailer again
        sb_ = SB.load(sys.argv[1])
        for i, spec in enumerate(sb_.get("shorts", []), 1):
            build(*sys.argv[1:4], spec, f"short_{i}")
    elif len(sys.argv) > 4 and sys.argv[4] == "all":
        build_all(*sys.argv[1:4])
    else:
        build(*sys.argv[1:4])
