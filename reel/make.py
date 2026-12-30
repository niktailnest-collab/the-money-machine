"""One film from script and voice to finished files, without anybody watching.

python reel/make.py <slug> ASSETS_DIR PICTURES_DIR OUT_DIR [--how "ai|plan|ai trial"] [--no-short]
Order: direct -> lay out every shot and look it over (faults are redone in a plainer way) -> draw -> sound -> measure -> Short -> thumbnails.
OUT: <slug>.mp4, <slug>_trailer_short.mp4, thumbnail(_1..3).jpg/png, timeline.json, short_timeline.json, description.txt, report.json
(the same names as the other film makers, so approval, website and upload work unchanged)
"""
import argparse
import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from reel import direct, film as F, render, sound  # noqa: E402
from studio import doc as D  # noqa: E402

EP = lambda slug, *p: os.path.join(ROOT, "episodes", slug, "reel", *p)


def lay_out(slug, a, k, out, short):
    """Assemble, look every shot over, put a plainer picture where one is faulty. Returns the film and what was changed."""
    name = "short_plan.json" if short else "plan.json"
    changed = []
    for turn in range(3):
        film = F.assemble(slug, a, k, out, short)
        r = asyncio.run(render.look_over(film, os.path.join(out, "short_cues.json" if short else "film_cues.json")))
        faulty = [(i, s) for i, s in enumerate(r["shots"]) if s["bad"]]
        broken = {int(m[1]) for m in (re.match(r"shot (\d+) ", e) for e in r["errors"]) if m}
        if not faulty and not broken:
            break
        P = json.load(open(EP(slug, name), encoding="utf-8"))
        for i in sorted({i for i, _ in faulty} | broken):
            s = film["shots"][i]
            print(f"[make] {s['line']} {s['do']}: {r['shots'][i]['bad'] or 'could not be drawn'}")
            if turn == 2:  # small faults that stay are reported, not hidden
                changed.append(f"{s['line']}: {'; '.join(r['shots'][i]['bad'])} (still there)")
                continue
            same = [q for q in P["lines"].get(s["line"], []) if q["do"] == s["do"]]
            for q in same[:1]:
                if turn == 0 and q["do"] not in ("say", "number", "clip", "page") and i not in broken:  # first: fewer words on it
                    for t in ("label", "sub", "peopleLabel", "stamp"):
                        q["a"].pop(t, None)
                else:
                    q.update(do="say", a=dict(text=split(s.get("fallback") or "")), enter=q.get("enter", "push"))
                changed.append(f"{s['line']}: {s['do']} made plainer")
        json.dump(P, open(EP(slug, name), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    return film, changed


def split(t):
    w = t.split()[:8]
    n = -(-len(w) // 2)
    return " ".join(w[:n]) + ("|" + " ".join(w[n:]) if len(w) > 3 else "")


def measure(path, film):
    """What a machine can know for certain about the finished file."""
    bad = []
    j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height,duration", "-of", "json", path], capture_output=True, text=True).stdout)
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    au = [s for s in j["streams"] if s["codec_type"] == "audio"]
    if [v["width"], v["height"]] != film["size"]:
        bad.append("wrong picture size")
    if not au or abs(float(au[0]["duration"]) - float(v["duration"])) > .25:
        bad.append("sound and picture don't end together")
    if abs(float(j["format"]["duration"]) - film["total"]) > .4:
        bad.append("wrong length")
    e = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vf", "fps=6,scale=320:-2,freezedetect=n=0.0006:d=2.6,blackdetect=d=0.4:pix_th=0.05", "-af", "ebur128,silencedetect=n=-48dB:d=1.6", "-f", "null", "-"], capture_output=True, text=True).stderr
    lufs = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", e)[-1])
    if not -15.6 <= lufs <= -12.8:
        bad.append(f"loudness {lufs} LUFS (should be about -14)")
    still = [(float(a), float(b)) for a, b in zip(re.findall(r"freeze_start: ([\d.]+)", e), re.findall(r"freeze_duration: ([\d.]+)", e))]
    bad += [f"nothing moves for {b:.1f} s at {a:.0f} s" for a, b in still if b > 3.4 and a + b < film["total"] - 1.5]
    bad += [f"black picture at {a} s" for a in re.findall(r"black_start:([\d.]+)", e)]
    bad += [f"silence at {float(a):.0f} s" for a in re.findall(r"silence_start: ([\d.]+)", e) if 0 < float(a) < film["total"] - 2]
    return dict(seconds=round(film["total"], 1), lufs=lufs, shots=len(film["shots"]), kinds=len({s["do"] for s in film["shots"]}), longest=round(max(s["t1"] - s["t0"] for s in film["shots"]), 1), bad=bad)


def one(slug, a, k, out, short, jobs):
    wrong = direct.unproven(slug, short)
    if wrong:
        raise SystemExit(f"[make] figures on screen that nobody said and no source has: {'; '.join(wrong)}")
    film, changed = lay_out(slug, a, k, out, short)
    n = "short" if short else "film"
    pic, end = os.path.join(out, f"_{n}.mp4"), os.path.join(out, f"{slug}{'_trailer_short' if short else ''}.mp4")
    subprocess.run([sys.executable, os.path.join(HERE, "render.py"), os.path.join(out, n + ".json"), pic, "--jobs", str(jobs)], check=True)
    sound.mix(os.path.join(out, n + ".json"), os.path.join(out, n + "_cues.json"), os.path.join(a, "short.wav" if short else "voice.wav"), os.path.join(k, "music"), pic, end)
    m = measure(end, film)
    m.update(changed=changed, missing=film["missing"])
    if short and m["seconds"] >= 60:
        m["bad"].append(f"the Short is {m['seconds']} s long: it must be under 60")
    json.dump(timeline(film, json.load(open(os.path.join(a, "short.json" if short else "voice.json")))), open(os.path.join(out, f"{'short_' if short else ''}timeline.json"), "w"), indent=1)
    shutil.rmtree(pic + "_parts", ignore_errors=True)
    os.remove(pic)
    print(f"[make] {n}: {m}")
    return m


def timeline(film, V):
    """Line by line: when it is said and what is seen (the learning loops and the description read this)."""
    out = []
    for t in V["lines"]:
        ss = [s for s in film["shots"] if s["line"] == t["id"] or t["id"] in s.get("also", [])]
        a, b = (ss[0]["t0"], ss[-1]["t1"]) if ss else (t["t0"] + film["lead"], t["t1"] + film["lead"])
        out.append(dict(lines=[[t["id"], t["t0"] + film["lead"], t["t1"] + film["lead"]]], mood=(film.get("score") or {}).get(t["id"][0], "lift"), t0=a, t1=b, pictures=[s["do"] for s in ss]))
    for x, y in zip(out, out[1:]):
        x["t1"] = y["t0"]
    out[-1]["t1"] = film["total"]
    return out


def stamp(doc, names, first, why):
    """Somebody who knows nothing sees the three thumbnails as small as on a phone, with the title: which one makes him tap, and does he see what it is about?"""
    try:
        from studio import ai
        small = [subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-vf", "scale=336:189", "-f", "image2", "-c:v", "mjpeg", "-q:v", "3", "-"], capture_output=True, check=True).stdout for f in names]
        r = ai.generate(f"""You scroll through YouTube on a phone. These {len(names)} pictures are thumbnails for the same video, in this order, as small as you would see them. Its title: "{doc['title']}".
Judge each honestly as a stranger who isn't in tech. Return JSON: {{"seen":[{{"n":1,"about":"what you think it is about","words":"the words you can read","clear":0-10,"tap":0-10,"wrong":"something broken, garbled or ugly in it, or empty"}}],"best":1,"why":"one sentence"}}""", want_json=True, images=small, max_tokens=3000, temperature=0)
        S = {int(x.get("n") or 0): x for x in r.get("seen") or [] if isinstance(x, dict)}
        mark = {n: float(S[n].get("tap") or 0) + .5 * float(S[n].get("clear") or 0) - (4 if len(str(S[n].get("wrong") or "")) > 4 else 0) for n in S if 1 <= n <= len(names)}
        print("[make] thumbnails seen small:", {n: (round(m, 1), S[n].get("about"), S[n].get("wrong")) for n, m in mark.items()}, flush=True)
        if len(mark) == len(names):
            n = max(mark, key=lambda n: (mark[n], n == first))
            return n, str(r.get("why") or why)[:200] if n == int(r.get("best") or 0) else why
    except Exception as e:  # noqa: BLE001 (a help, never a hurdle)
        print(f"[make] the thumbnails weren't compared ({type(e).__name__})", flush=True)
    return first, why


def thumbs(slug, k, out, real=False):
    """Three thumbnails in the film's own look, from the script's ideas: figures against each other, people, a human moment."""
    doc, P = D.load(slug), json.load(open(EP(slug, "plan.json"), encoding="utf-8"))
    T = (doc.get("thumbs") or [])[:3]
    pics = direct.pictures(slug, k)
    stills = [i for i, v in pics.items() if os.path.exists(os.path.join(k, "scenes", i + ".png")) and re.search(r"\b(he|she|man|woman|sits|head)\b", v["what"])]
    crowd = next((s["a"] for v in P["lines"].values() for s in v if s["do"] == "crowd"), dict(n=15))
    os.makedirs(out, exist_ok=True)
    shots = []
    from studio import board
    B = board.load(slug)
    for i, t in enumerate(T):
        words = str(t["words"]).upper()
        b = next((x for x in B.get("thumbs") or [] if x["words"] == words), None)
        i_ = board.job(b["see"], b.get("style") or B["style"], False)["id"] if b else ""
        if b and os.path.exists(os.path.join(k, "scenes", i_ + ".png")):
            a = dict(words=words, v="scene", still=i_, side=b["side"], face=b["face"])
            F.picture(a, k, k, out, [])
            shots.append(dict(line=f"T{i + 1}", do="thumb", a=a, mode="dark", t0=i * 3., t1=i * 3. + 3, words=[], enter="cut"))
            continue
        two = len(words.split("|")) == 2 and any(re.search(r"\d", x) for x in words.split("|"))
        a = dict(words=words, v="versus" if i == 0 and two else "photo" if i == 1 and stills else "people", n=min(60, crowd.get("n", 15)))
        if a["v"] == "photo":
            a["still"] = stills[0]
            F.picture(a, k, k, out, [])
        shots.append(dict(line=f"T{i + 1}", do="thumb", a=a, mode="dark", t0=i * 3., t1=i * 3. + 3, words=[], enter="cut"))
    if not shots:
        return []
    film = dict(size=[1920, 1080], fps=30, total=len(shots) * 3., world=P["world"], shots=shots, notes=[], captions=[])
    d = os.path.join(out, "_t")
    asyncio.run(render.stills(film, [i * 3 + 2.6 for i in range(len(shots))], d))
    names = []
    for i, f in enumerate(sorted(os.listdir(d)), 1):
        o = os.path.join(out, f"thumbnail_{i}.jpg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(d, f), "-vf", "scale=1280:720:flags=lanczos", "-q:v", "2", o], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(d, f), "-vf", "scale=1280:720:flags=lanczos", o[:-3] + "png"], check=True)
        names.append(o)
    shutil.rmtree(d)
    first, why = direct.apart(doc["title"], [t["words"] for t in T[:len(names)]]), "says something the title does not"
    if real and any(x["a"]["v"] == "scene" for x in shots):
        first, why = stamp(doc, names, first, why)
    for x in ("jpg", "png"):
        shutil.copy(os.path.join(out, f"thumbnail_{first}." + x), os.path.join(out, "thumbnail." + x))
    if real:
        D.save(slug, "thumb_choice.json", dict(slug=slug, chosen=first, judge=dict(why=why), options=[dict(n=i, words=t["words"], why=t.get("why", "")) for i, t in enumerate(T, 1)]))
    return names


def main():
    p = argparse.ArgumentParser()
    p.add_argument("slug"); p.add_argument("assets"); p.add_argument("pics"); p.add_argument("out")
    p.add_argument("--how", default="plan"); p.add_argument("--no-short", action="store_true"); p.add_argument("--real", action="store_true"); p.add_argument("--jobs", type=int, default=max(2, (os.cpu_count() or 2)))
    x = p.parse_args()
    a, k, out = (os.path.abspath(q) for q in (x.assets, x.pics, x.out))
    os.makedirs(out, exist_ok=True)
    how, t0 = x.how.split(), time.time()
    trial = "trial" in how
    alone = D.is_short(D.load(x.slug))  # a Short of its own: no film, no thumbnails
    keep = {}
    if trial:  # the plans that are there are put back afterwards
        keep = {n: open(EP(x.slug, n), encoding="utf-8").read() for n in ("plan.json", "short_plan.json") if os.path.exists(EP(x.slug, n))}
    try:
        new = lambda tall, n: ("ai" in how and (trial or not direct.fits(x.slug, tall))) or not os.path.exists(EP(x.slug, n))  # noqa: E731
        if not alone and new(False, "plan.json"):
            direct.direct(x.slug, a, k, wait=x.real)
        if not x.no_short and new(True, "short_plan.json"):
            direct.direct(x.slug, a, k, tall=True, wait=x.real)
        rep = dict(how=x.how)
        if not alone:
            rep["film"] = one(x.slug, a, k, out, False, x.jobs)
        if not x.no_short:
            rep["short"] = one(x.slug, a, k, out, True, x.jobs)
        rep["thumbs"] = [] if alone else [os.path.basename(f) for f in thumbs(x.slug, k, out, x.real)]
        P = json.load(open(EP(x.slug, "short_plan.json" if alone else "plan.json"), encoding="utf-8"))
        rep.update(idea=P.get("idea"), by=P.get("by", "hand"), ruled=P.get("ruled", []), minutes=round((time.time() - t0) / 60, 1))
        json.dump(rep, open(os.path.join(out, "report.json"), "w"), indent=1, ensure_ascii=False)
        json.dump(rep, open(EP(x.slug, "trial_report.json" if trial else "report.json"), "w"), indent=1, ensure_ascii=False)
        open(os.path.join(out, "short_source.txt"), "w").write("own\n")
        try:
            from studio import describe
            describe.build(x.slug, os.path.join(out, "short_timeline.json" if alone else "timeline.json"), os.path.join(out, "description.txt"))
        except (OSError, KeyError) as e:
            rep["short" if alone else "film"]["bad"].append(f"no description ({type(e).__name__})")
        if not trial:
            direct.remember(x.slug)
            r, q = rep["short" if alone else "film"], rep.get("short") or {}  # what the conductor reads before it shows the film to the owner
            if x.real:  # (a try-out never touches what the studio knows about the film it is making)
                D.save(x.slug, "doc_report.json", dict(slug=x.slug, maker="story engine", seconds=round(r["seconds"]), short_seconds=round(q.get("seconds", 0)), shots=r["shots"], gate=r["bad"], short_gate=q.get("bad", []),
                                                    notes=[f"picture missing: {m}" for m in r["missing"]], redo=[], moving=0, meant_to_move=0))
    except direct.Waiting as e:  # the conductor sees this note and starts again when the allowance is back
        import datetime
        json.dump(dict(at=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), tried=[str(e)]), open(os.path.join(ROOT, "data", "ai_exhausted.json"), "w"), indent=1)
        raise SystemExit("[make] waiting for the free AIs; the plan so far is saved")
    finally:
        for n in ("plan.json", "short_plan.json"):
            if os.path.exists(EP(x.slug, n)):
                shutil.copy(EP(x.slug, n), os.path.join(out, n))
                if trial:
                    shutil.copy(EP(x.slug, n), EP(x.slug, "trial_" + n))
        for n, t in keep.items():
            open(EP(x.slug, n), "w", encoding="utf-8").write(t)
        shutil.rmtree(os.path.join(out, "frames"), ignore_errors=True)
    print(f"[make] done in {rep['minutes']} min")


if __name__ == "__main__":
    main()
