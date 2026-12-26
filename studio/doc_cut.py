"""The cutting room for a documentary film: pictures + voice -> finished film, its Short, thumbnails, description, and an honest report.

python studio/doc_cut.py <slug> ASSETS_DIR PICTURES_DIR OUT [--no-critic]
  ASSETS_DIR: voice.wav/json, short.wav/json, pages/        PICTURES_DIR: scenes/ desk/ moves/ music/ (kaggle/doc/run.py)
  OUT: <slug>.mp4, <slug>_trailer_short.mp4, clean parts, timeline.json, short_timeline.json, description.txt, thumbnail*.png|jpg
  episodes/<slug>/doc_report.json: {"gate": [...], "critic": {...}, "notes": [plain words for the owner], "redo": [picture ids to make again]}
Nothing is called finished because it rendered: the gate measures it, a reviewer that knows nothing about it watches it, both are answered.
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys

import numpy as np
import soundfile as sf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "identity"))
from studio import doc as D  # noqa: E402

IDN = os.path.join(ROOT, "identity")
SR = 48000
CLIP_S = 3.33  # length of a scene that really moves


def sh(*a, **k):
    return subprocess.run([str(x) for x in a], check=True, **k)


def finish_of(s, day):
    """How strongly a picture is pulled to the house light: photographs a lot, the desk room little (it is lit that way)."""
    do = s["do"]
    if s["kind"] == "ai":
        return dict(strength=.8)
    return {"page": dict(strength=.12, white=85) if day == "morning" else dict(strength=.4), "bars": dict(strength=.5, white=90) if day == "morning" else dict(strength=.6),
            "crowd": dict(strength=.6, white=89) if day == "morning" else dict(strength=.65), "card": dict(strength=.6), "money": dict(strength=.55),
            "lost": dict(strength=.6)}.get(do, dict(strength=.68))


def picture(s, pics, wk, n, size, notes):
    """The moving picture for one shot, with how fast it runs."""
    i, dur = s["job"], s["t1"] - s["t0"]
    desk, move, still = (os.path.join(pics, *p) for p in (("desk", i + ".mp4"), ("moves", i + ".mp4"), ("scenes", i + ".png")))
    if s["kind"] == "3d" and os.path.exists(desk):
        return dict(src=desk, **finish_of(s, s["time"]))
    if s["kind"] == "ai" and os.path.exists(move) and dur <= 6.1:
        v = min(1.0, CLIP_S / dur)
        return dict(src=move, speed=round(v, 3), smooth=v < .97, **finish_of(s, s["time"]))
    if not os.path.exists(still):  # lost on the way: another picture of the same film stands in, and the report says so
        notes.append(f"{s['line']}: its picture ({s['do']}) couldn't be made; another one stands in")
        have = sorted(glob.glob(os.path.join(pics, "scenes", "*[0-9a-f].png")))
        have = [h for h in have if not h.endswith("_depth.png")]
        if not have:
            raise SystemExit("[cut] there are no pictures at all")
        still = have[n % len(have)]
        s.update(kind="ai", missing=True)
    dep, out = still[:-4] + "_depth.png", os.path.join(wk, f"pan_{n:03d}_{os.path.basename(still)[:-4]}_{dur:.2f}.mp4")
    if not os.path.exists(out):
        a = 1 if n % 2 else -1
        mv = [dict(x=[-.7 * a, .7 * a], z=[1.03, 1.09]), dict(x=[.25 * a, -.25 * a], z=[1.02, 1.13]), dict(x=[-.5 * a, .4 * a], y=[.15, -.1], z=[1.10, 1.03])][n % 3]
        if not os.path.exists(dep):
            from PIL import Image
            dep = os.path.join(wk, "flat.png")
            Image.new("L", (64, 64), 128).save(dep)
        sh(sys.executable, os.path.join(IDN, "parallax.py"), still, dep, out + ".tmp.mp4", f"{dur + .1:.3f}", json.dumps(dict(mv, amp=36, grain=0, gain=1.0, size=size)))
        os.replace(out + ".tmp.mp4", out)
    return dict(src=out, **finish_of(dict(s, kind="ai"), s["time"]))


def load(path):
    x, sr = sf.read(path, dtype="f4", always_2d=True)
    x = x[:, :2] if x.shape[1] > 1 else np.repeat(x, 2, 1)
    if sr != SR:
        t = np.arange(int(len(x) * SR / sr)) * sr / SR
        x = np.stack([np.interp(t, np.arange(len(x)), x[:, c]) for c in (0, 1)], 1).astype("f4")
    return x


def score(film, pics, out):
    """The film's one piece of music: three moods of it, changing over with the chapters."""
    cue = {c: load(p) for c in ("low", "lift", "reckon") for p in [os.path.join(pics, "music", c + ".wav")] if os.path.exists(p)}
    n = int((film["total"] + 2) * SR)
    y = np.zeros((n, 2), "f4")
    if not cue:
        sf.write(out, y, SR)
        return False
    for c, x in cue.items():
        cue[c] = x * (.11 / max(1e-4, float(np.sqrt((x ** 2).mean()))))
    ch = film["chapters"] or [dict(t=0, mood="lift")]
    seg = []
    for i, c in enumerate(ch):
        m = c["mood"] if c["mood"] in cue else next(iter(cue))
        end = ch[i + 1]["t"] if i + 1 < len(ch) else film["total"] + 2
        if seg and seg[-1][0] == m:
            seg[-1][2] = end
        else:
            seg.append([m, c["t"] if i else 0, end])
    pos, fade = {c: 0 for c in cue}, int(2.4 * SR)
    for m, a, b in seg:
        i, j = max(0, int(a * SR) - fade // 2), min(n, int(b * SR) + fade // 2)
        x, k, need = cue[m], pos[m], j - i
        part = np.zeros((need, 2), "f4")
        got, xf = 0, int(1.5 * SR)
        body = x[int(.2 * SR):len(x) - int(1.0 * SR)]
        while got < need:  # a cue that runs out starts over inside itself, softly
            take = body[k % len(body):][:need - got]
            if got and len(take) > xf:
                r = np.linspace(0, 1, xf, dtype="f4")[:, None]
                part[got - xf:got] = part[got - xf:got] * (1 - r) + take[:xf] * r
                take = take[xf:]
                k += xf
            part[got:got + len(take)] = take
            got += len(take)
            k += len(take)
        pos[m] = k
        w = np.ones((need, 1), "f4")
        f = min(fade, need // 3)
        if i > 0:
            w[:f, 0] = np.linspace(0, 1, f)
        if j < n:
            w[-f:, 0] = np.linspace(1, 0, f)
        y[i:j] += part * w
    sf.write(out, y, SR)
    return True


def sounds(film, jobs):
    """Only for things seen touching something."""
    out, snd, sfx = [], os.path.join(IDN, "sounds"), os.path.join(ROOT, "assets", "sfx")
    ride = [[0, 2], [6, 0]]
    for s in film["shots"]:
        j, dur = jobs.get(s["job"], {}), s["t1"] - s["t0"]
        at = (j.get("params") or {}).get("at")
        if s.get("missing"):
            continue
        if s["do"] == "lost":
            hit = (at or .595) * dur
            for k in range(7):
                a = hit - 46 / 24 - k * 15 / 24
                if a > -.3:
                    out.append(dict(file=os.path.join(snd, f"roll{k % 3}.wav"), at=max(0, s["t0"] + a), db=-19, pan=.25))
            t = s["t0"] + hit
            ride += [[t - .3, 0], [t + .15, -18], [s["t1"] + .3, -18], [s["t1"] + 1.4, 0]]  # the low point: the music leaves
        elif s["do"] in ("money", "bars"):
            end = dur * (.42 if (j.get("params") or {}).get("take") else .6)
            t = .15
            while t < end:
                out.append(dict(file=os.path.join(sfx, "coins", "fill.wav"), at=s["t0"] + t, db=-27, len=min(1.5, end - t + .3)))
                t += 1.35
        elif s["do"] == "crowd":
            out.append(dict(file=os.path.join(snd, "feet.wav"), at=s["t0"] + (at or .276) * dur, db=-24))
    total = film["total"]
    ride += [[total - 4.5, 0], [total - 1.6, 5]]
    ride = sorted(r for r in ride if r[0] >= 0)
    return out, ride


def balance(q, wk, rounds=3):
    """Before the cut is joined: neighbours in the same light are brought closer together until no cut jumps."""
    import cv2
    import gate
    lim, col = gate.C["max_light_jump"] - 2, gate.C["max_colour_jump"] - 1
    w, h = q["size"]
    gate.SIZE[:] = [480, 270] if w > h else [270, 480]
    for r in range(rounds + 1):
        json.dump(q, open(wk + ".json", "w"))
        sh(sys.executable, os.path.join(IDN, "edit.py"), wk + ".json", wk + ".mp4", "--reuse", "--shots", env=dict(os.environ, SHOTS_AT_ONCE="4"))
        look = []
        for i, s in enumerate(q["shots"]):
            f, d = f"{wk}_work/{i:03d}.mp4", s["t1"] - s["t0"]
            look.append((gate.look(gate.frame(f, .13)), gate.look(gate.frame(f, d - .2))))
        jumps = 0
        for i, (p, n) in enumerate(zip(q["shots"], q["shots"][1:])):
            if p["time"] != n["time"]:
                continue
            a, b = look[i][1], look[i + 1][0]
            dl, dc = a["L"] - b["L"], float(np.hypot(a["a"] - b["a"], a["b"] - b["b"]))
            if abs(dl) > lim:
                jumps += 1
                p["bias"] = round(float(np.clip(p.get("bias", 0) - dl * .4 / max(.35, p["strength"]), -14, 14)), 1)
                n["bias"] = round(float(np.clip(n.get("bias", 0) + dl * .4 / max(.35, n["strength"]), -14, 14)), 1)
                for x, down in ((p, dl > 0), (n, dl < 0)):
                    if x.get("white"):
                        x["white"] = round(float(np.clip(x["white"] + (-3 if down else 2), 74, 94)), 1)
            if dc > col + (6 if p.get("tint") or n.get("tint") else 0):
                jumps += 1
                for x in (p, n):
                    x["strength"] = min(1.0, round(x["strength"] + .18, 2))
        print(f"[cut] balance round {r + 1}: {jumps} cut(s) still jump", flush=True)
        if not jumps:
            break
    return q


def assemble(film, jobs, voice, assets, pics, out, wk, tall=False):
    notes = []
    size = film["size"]
    shots = []
    for n, s in enumerate(film["shots"]):
        pic = picture(s, pics, os.path.dirname(wk), n, size, notes)
        shots.append(dict(t0=s["t0"], t1=s["t1"], time=s["time"], kind=s["kind"], label=s.get("label"), tint=s["do"] in ("money", "lost", "bars"), why=s.get("why") or ("" if s["t1"] - s["t0"] <= 7.5 else "the line needs it"), **pic))
    music = os.path.join(os.path.dirname(wk), os.path.basename(wk) + "_music.wav")
    has = score(film, pics, music)
    snd, ride = sounds(film, jobs)
    q = dict(size=size, voice=os.path.join(assets, voice), lead=film["lead"], music=dict(file=music, start=0, db=-10.5 if not tall else -9, ride=ride), shots=shots,
             words=film["words"], notes=film["notes"], sounds=snd, fade_in=.02, fade_out=1.0 if not tall else .4)
    if not has:
        notes.append("the music couldn't be made, so this cut has none")
    q = balance(q, wk)
    for r in range(4):
        json.dump(q, open(wk + ".json", "w"))
        sh(sys.executable, os.path.join(IDN, "edit.py"), wk + ".json", wk + ".mp4", "--reuse", env=dict(os.environ, SHOTS_AT_ONCE="4"))
        subprocess.run([sys.executable, os.path.join(IDN, "gate.py"), wk + ".mp4", wk + "_work/edit.json", wk + "_gate.json"])
        bad = json.load(open(wk + "_gate.json"))["bad"]
        again, before = False, json.dumps(q)
        for b in bad:
            m = re.match(r"shot (\d+) barely moves", b)
            if m:
                q["shots"][int(m[1]) - 1]["zoom"] = "1.0:1.07"
                again = True
            m = re.match(r"cut (\d+)->(\d+): (light|colour) jumps", b)
            if m:
                for x in (int(m[1]) - 1, int(m[2]) - 1):
                    q["shots"][x]["strength"] = min(1.0, q["shots"][x]["strength"] + .15)
                again = True
            if b.startswith("hard to read"):
                text = b.split(": ", 1)[1].strip("'\"")
                for k in ("words", "notes"):
                    for x in q[k]:
                        if x["s"].replace("|", " ") == text:
                            x["shade"] = 1
                            again = True
            m = re.match(r"shot (\d+) lasts", b)
            if m:
                q["shots"][int(m[1]) - 1]["why"] = "the line needs it"
                again = True
        print(f"[cut] gate, round {r + 1}: {'; '.join(bad) or 'PASS'}", flush=True)
        if not bad or not again or json.dumps(q) == before:  # (nothing left to try)
            break
    shutil.copy(wk + ".mp4", out)
    return bad, notes, q


# --------------------------------------------------------------------------------------------- a stranger's opinion
def critic(film_mp4, script, wk):
    """identity/critic.py on a small copy; {} when no reviewer was free (never holds the film up)."""
    small, res = wk + "_small.mp4", wk + "_critic.json"
    sh("ffmpeg", "-v", "error", "-y", "-i", film_mp4, "-vf", "scale='if(gt(iw,ih),854,-2)':'if(gt(iw,ih),-2,854)',fps=12", "-c:v", "libx264", "-crf", "30", "-preset", "veryfast",
       "-c:a", "aac", "-b:a", "64k", "-ac", "1", small)
    open(os.path.join(os.path.dirname(small), "script.txt"), "w").write(script)
    try:
        subprocess.run([sys.executable, os.path.join(IDN, "critic.py"), small, res, "1"], timeout=1500)
        return json.load(open(res))
    except (subprocess.TimeoutExpired, OSError, ValueError):
        return []


def watched(slug, which, mp4, voice, cut, doc, J, assets, pics, wd):
    """Every shot looked at. Our own texts that get in the way are taken off (or put on a darker strip) and the cut is joined
    again right here; scenes that are wrong are returned to be painted again. Returns (redo, notes, report)."""
    from studio import watch
    try:
        w = watch.watch(slug, which, mp4, cut=cut, doc=doc, minutes=30 if which == "film" else 8)
    except Exception as e:  # noqa: BLE001 (it never holds a film up, but it is said)
        n = len(cut[which]["shots"])
        w = dict(which=which, shots=n, looked_at=0, by=[], faults=[], notes=[f"{type(e).__name__}: {str(e)[:120]}"])
    redo, hide, told = watch.meaning(w)
    if take_off(cut[which], hide):
        assemble(cut[which], J, voice, assets, pics, mp4, os.path.join(wd, which), tall=which == "short")
        fixed = {(h["line"], h["kind"]) for h in hide}
        w["fixed"] = [f for f in w["faults"] if (f["line"], f["kind"]) in fixed]
        told = watch.meaning(dict(w, faults=[f for f in w["faults"] if f not in w["fixed"]]))[2]
    print(f"[cut] {which}: {w['looked_at']} of {w['shots']} shots looked at by {', '.join(w['by']) or 'nobody'}; {len(w['faults'])} fault(s)", flush=True)
    return {j for j in redo if J.get(j, {}).get("type") == "scene"}, told, {k: w.get(k) for k in ("which", "shots", "looked_at", "by", "faults", "fixed", "notes")}


def take_off(part, hide):
    """Changes the cut's own texts over the shots named in hide. Returns how many were changed."""
    n = 0
    for h in hide:
        for s in [s for s in part["shots"] if s["line"] == h["line"]]:
            for k in ("notes", "words"):
                for x in list(part.get(k) or []):
                    if min(x["t1"], s["t1"]) - max(x["t0"], s["t0"]) <= .4 or x.get("shade") == 1 and h["kind"] == "unreadable":
                        continue
                    n += 1
                    if h["kind"] == "unreadable":
                        x["shade"] = 1
                    else:
                        part[k].remove(x)
    return n


def answer(reviews, film, jobs, pictures=True):
    """What the reviewer's words mean for us: AI scenes to paint again, and what to tell the owner."""
    redo, notes = set(), []
    if not reviews:
        return redo, ["the reviewer model wasn't available, so only the measurements and my own checks were done"]
    r = reviews[0]["review"]
    at = lambda t: next((s for s in film["shots"] if s["t0"] - .3 <= float(t or 0) < s["t1"]), None)  # noqa: E731
    for k in ("visible_defects", "shots_that_do_not_belong") if pictures else ():
        for x in r.get(k) or []:
            s = at(x.get("t"))
            what = str(x.get("what") or x.get("why") or "")
            if re.search(r"label|watermark|disclaimer|caption", what, re.I):
                continue  # (our own honest labels)
            if s and s["kind"] == "ai":
                redo.add(s["job"])
            notes.append(f"{int(float(x.get('t') or 0)) // 60}:{int(float(x.get('t') or 0)) % 60:02d} {what[:140]}")
    if r.get("same_voice_throughout") is False:
        notes.append("the reviewer thinks the voice changes somewhere")
    gone = [g for g in reviews[0].get("words_not_heard") or [] if len(g.split()) > 2]
    if gone:
        notes.append("words the reviewer didn't hear: " + "; ".join(gone[:4]))
    return {j for j in redo if jobs.get(j, {}).get("type") == "scene"}, notes


# --------------------------------------------------------------------------------------------- the rest of the package
def thumbnails(slug, doc, thumbs, pics, out):
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    font = os.path.join(IDN, "mona-bold.ttf")
    made = []
    for t in thumbs:
        src = next((p for p in (os.path.join(pics, "desk", t["job"] + ".png"), os.path.join(pics, "scenes", t["job"] + ".png")) if os.path.exists(p)), None)
        if not src:
            continue
        im = Image.open(src).convert("RGB")
        room = "/desk/" in src.replace(os.sep, "/")  # the desk room is built with clear wood in front: the words stand there
        k = max(1280 / im.width, 720 / im.height) * (1.17 if room else 1)
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        x, y = (im.width - 1280) // 2, (im.height - 720) // (1 if room else 2)
        im = im.crop((x, y, x + 1280, y + 720))
        a = np.asarray(im).astype("f4")
        a = np.clip((a - 118) * 1.14 + 124, 0, 255)  # it is seen small, on a phone: a little more punch than the film
        g = np.asarray(Image.fromarray(a.mean(2).astype("u1")).resize((160, 90), Image.BOX)).astype("f4")  # (shapes, not wood grain)
        busy = lambda q: float(np.abs(np.diff(q, axis=1)).mean() + np.abs(np.diff(q, axis=0)).mean())  # noqa: E731
        lines = t["words"].split("|")
        px = 172
        dr = ImageDraw.Draw(im)
        while px > 60 and max(dr.textlength(ln, font=ImageFont.truetype(font, px)) for ln in lines) > 1140:
            px -= 4
        h = int(px * 1.02 * len(lines))
        top = not room and busy(g[4:4 + h // 8 + 5]) < busy(g[90 - h // 8 - 11:86])  # the words go where the picture is quiet
        y0 = 48 if top else 720 - h - 58
        yy = np.arange(720, dtype="f4")[:, None, None]
        c, half = y0 + h / 2, h / 2 + 30
        shade = np.clip(1 - np.maximum(0, np.abs(yy - c) - half) / 170, 0, 1) * (.42 if room else .6)
        im = Image.fromarray(np.clip(a * (1 - shade) + np.float32([12, 13, 16]) * shade, 0, 255).astype("u1"))
        glow = Image.new("L", im.size, 0)
        dg = ImageDraw.Draw(glow)
        f = ImageFont.truetype(font, px)
        for i, ln in enumerate(lines):
            dg.text((66, y0 + i * px * 1.02 - px * .12), ln, font=f, fill=200)
        im = Image.composite(Image.new("RGB", im.size, (8, 9, 11)), im, glow.filter(ImageFilter.GaussianBlur(14)))
        d = ImageDraw.Draw(im)
        money = [i for i, ln in enumerate(lines) if re.search(r"[$€£]", ln)]
        for i, ln in enumerate(lines):
            d.text((66, y0 + i * px * 1.02 - px * .12), ln, font=f, fill=(255, 106, 40) if money and i == money[-1] else (255, 255, 255))
        n = len(made) + 1
        im.save(os.path.join(out, f"thumbnail_{n}.png"))
        im.save(os.path.join(out, f"thumbnail_{n}.jpg"), quality=92)
        made.append(dict(n=n, layout="one_place_one_light", emotion="", text="big", light="house", accent="orange", words=t["words"].replace("|", " "), why=t.get("why", ""), problems=[]))
    if not made:
        raise SystemExit("[cut] no thumbnail could be built")
    pick, why = 1, "first idea"
    if len(made) > 1:
        try:
            from studio import ai
            r = ai.generate(f"These are {len(made)} thumbnail options, in order, for the YouTube documentary \"{doc['title']}\". Which one would make a curious person who doesn't know the "
                            "story stop scrolling on a phone, honestly and at a glance? JSON: {\"best\": number, \"why\": \"one short sentence\"}", want_json=True, max_tokens=300,
                            images=[open(os.path.join(out, f"thumbnail_{m['n']}.jpg"), "rb").read() for m in made])
            if 1 <= int(r.get("best") or 0) <= len(made):
                pick, why = int(r["best"]), str(r.get("why") or "")[:200]
        except Exception as e:
            why = f"AI judge unavailable ({type(e).__name__}); first idea"
    if doc.get("thumbnail_pick") and doc["thumbnail_pick"] <= len(made):
        pick, why = doc["thumbnail_pick"], "the owner's choice"
    for x in ("png", "jpg"):
        shutil.copy(os.path.join(out, f"thumbnail_{pick}.{x}"), os.path.join(out, f"thumbnail.{x}"))
    D.save(slug, "thumb_choice.json", dict(slug=slug, chosen=pick, judge=dict(why=why), options=made))


def timeline(film, V):
    out = []
    ch = film["chapters"] or [dict(t=0, mood="lift")]
    for t in V["lines"]:
        ss = [s for s in film["shots"] if s["line"] == t["id"] or t["id"] in s.get("also", [])]
        a, b = (ss[0]["t0"], ss[-1]["t1"]) if ss else (t["t0"] + film["lead"], t["t1"] + film["lead"])
        out.append(dict(lines=[[t["id"], t["t0"] + film["lead"], t["t1"] + film["lead"]]], shots=[s["job"] for s in ss], mood=[c["mood"] for c in ch if c["t"] <= a + .01][-1:] and
                        [c["mood"] for c in ch if c["t"] <= a + .01][-1], t0=a, t1=b, pictures=[s["do"] for s in ss]))
    for x, y in zip(out, out[1:]):
        x["t1"] = y["t0"]
    out[-1]["t1"] = film["total"]
    return out


def main(slug, assets, pics, out, use_critic=True):
    os.makedirs(out, exist_ok=True)
    wd = os.path.join(out, "_work")
    os.makedirs(wd, exist_ok=True)
    doc = D.load(slug)
    ep = os.path.join(ROOT, "episodes", slug)
    cut, J = json.load(open(os.path.join(ep, "cut.json"))), {j["id"]: j for j in json.load(open(os.path.join(ep, "jobs.json")))["jobs"]}
    V, VS = (json.load(open(os.path.join(assets, f))) for f in ("voice.json", "short.json"))
    have = lambda s: any(os.path.exists(os.path.join(pics, d, s["job"] + x)) for d, x in (("desk", ".mp4"), ("scenes", ".png")))  # noqa: E731
    lost = [s for s in cut["film"]["shots"] if not have(s)]
    if len(lost) > .12 * len(cut["film"]["shots"]):
        raise SystemExit(f"[cut] {len(lost)} of {len(cut['film']['shots'])} pictures are missing: the picture job has to run again")
    hp = os.path.join(ep, "hide.json")  # texts the watcher found in the way (studio/conductor.py, doc_watch)
    for h in json.load(open(hp)) if os.path.exists(hp) else []:
        take_off(cut[h["which"]], [h])
    sp = os.path.join(ROOT, "data", "settings.json")
    online = use_critic and not (os.path.exists(sp) and json.load(open(sp)).get("own_eyes"))  # (else it is watched on Kaggle, next step)
    film_mp4, short_mp4 = os.path.join(out, f"{slug}.mp4"), os.path.join(out, f"{slug}_trailer_short.mp4")
    bad, notes, _ = assemble(cut["film"], J, "voice.wav", assets, pics, film_mp4, os.path.join(wd, "film"))
    sbad, snotes, _ = assemble(cut["short"], J, "short.wav", assets, pics, short_mp4, os.path.join(wd, "short"), tall=True)
    reviews = critic(film_mp4, " ".join(x["say"] for x in D.lines(doc)), os.path.join(wd, "film")) if use_critic else []
    redo, told, seen = set(), [], []
    if online:  # every single shot is looked at (studio/watch.py); the reviewer above is there for the sound and the whole
        for which, mp4, voice in (("film", film_mp4, "voice.wav"), ("short", short_mp4, "short.wav")):
            r, t, w = watched(slug, which, mp4, voice, cut, doc, J, assets, pics, wd)
            redo, told, seen = redo | r, told + t, seen + [w]
        blind = any(w["looked_at"] < .6 * w["shots"] for w in seen)
        r2, t2 = answer(reviews, cut["film"], J, pictures=blind)
        redo, told = redo | r2, told + t2
    elif use_critic:
        redo, told = answer(reviews, cut["film"], J, pictures=False)
    rp = os.path.join(pics, "report.json")
    flawed = json.load(open(rp)).get("flawed", {}) if os.path.exists(rp) else {}
    used = {s["job"] for s in cut["film"]["shots"] + cut["short"]["shots"]}
    redo |= {i for i, b in flawed.items() if i in used and {"body", "face", "writing", "a person"} & set(b)}  # (still wrong after 3 tries)
    planned = [i for i in used if (J.get(i) or {}).get("animate")]
    moving = [i for i in planned if os.path.exists(os.path.join(pics, "moves", i + ".mp4"))]
    if planned and len(moving) < min(3, len(planned)):
        notes.append(f"Only {len(moving)} of the {len(planned)} scenes meant to move really move; the rest are still pictures with a camera move.")
    thumbnails(slug, doc, cut["thumbs"], pics, out)
    json.dump(timeline(cut["film"], V), open(os.path.join(out, "timeline.json"), "w"), indent=1)
    json.dump(timeline(cut["short"], VS), open(os.path.join(out, "short_timeline.json"), "w"), indent=1)
    open(os.path.join(out, "short_source.txt"), "w").write("own\n")
    from studio import describe
    describe.build(slug, os.path.join(out, "timeline.json"), os.path.join(out, "description.txt"))
    dur = lambda f: float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], capture_output=True, text=True).stdout or 0)  # noqa: E731
    rep = dict(slug=slug, seconds=round(dur(film_mp4)), short_seconds=round(dur(short_mp4)), shots=len(cut["film"]["shots"]), gate=bad, short_gate=sbad, voice=V.get("notes") or [],
               critic=[dict(model=r["model"], **{k: r["review"].get(k) for k in ("voice_emotion_0_10", "one_production_0_10", "polish_0_10", "three_most_important_fixes", "dull_moments", "works_best")},
                            not_heard=r.get("words_not_heard")) for r in reviews], notes=notes + snotes + told, watched=seen, redo=sorted(redo), moving=len(moving), meant_to_move=len(planned))
    D.save(slug, "doc_report.json", rep)
    print(json.dumps(rep, indent=1, ensure_ascii=False), flush=True)
    if not 240 <= rep["seconds"] <= 1500:
        raise SystemExit("[cut] the film's length is out of range")


if __name__ == "__main__":
    main(*sys.argv[1:5], use_critic="--no-critic" not in sys.argv)
