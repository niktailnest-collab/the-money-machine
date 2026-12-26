"""One film from script and voice to finished files, without anybody watching.

python reel/make.py <slug> ASSETS_DIR PICTURES_DIR OUT_DIR [--how "ai|plan|ai trial"] [--no-short]
Order: direct -> lay out every shot and look it over (faults are redone in a plainer way) -> draw -> sound -> measure -> Short -> thumbnails.
OUT: <slug>.mp4, <slug>_short.mp4, thumbnail_1..3.jpg, timeline.json, short_timeline.json, description.txt, report.json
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
    film, changed = lay_out(slug, a, k, out, short)
    n = "short" if short else "film"
    pic, end = os.path.join(out, f"_{n}.mp4"), os.path.join(out, f"{slug}{'_short' if short else ''}.mp4")
    subprocess.run([sys.executable, os.path.join(HERE, "render.py"), os.path.join(out, n + ".json"), pic, "--jobs", str(jobs)], check=True)
    sound.mix(os.path.join(out, n + ".json"), os.path.join(out, n + "_cues.json"), os.path.join(a, "short.wav" if short else "voice.wav"), os.path.join(k, "music"), pic, end)
    m = measure(end, film)
    m.update(changed=changed, missing=film["missing"])
    json.dump(dict(total=film["total"], chapters=film["chapters"], shots=[{x: s.get(x) for x in ("line", "t0", "t1", "do", "mode")} for s in film["shots"]]), open(os.path.join(out, f"{'short_' if short else ''}timeline.json"), "w"), indent=1)
    shutil.rmtree(pic + "_parts", ignore_errors=True)
    os.remove(pic)
    print(f"[make] {n}: {m}")
    return m


def thumbs(slug, k, out):
    """Three thumbnails in the film's own look, from the script's ideas: figures against each other, people, a human moment."""
    doc, P = D.load(slug), json.load(open(EP(slug, "plan.json"), encoding="utf-8"))
    T = (doc.get("thumbs") or [])[:3]
    pics = direct.pictures(slug, k)
    stills = [i for i, v in pics.items() if os.path.exists(os.path.join(k, "scenes", i + ".png")) and re.search(r"\b(he|she|man|woman|sits|head)\b", v["what"])]
    crowd = next((s["a"] for v in P["lines"].values() for s in v if s["do"] == "crowd"), dict(n=15))
    os.makedirs(out, exist_ok=True)
    shots = []
    for i, t in enumerate(T):
        words = str(t["words"]).upper()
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
        names.append(o)
    shutil.rmtree(d)
    return names


def main():
    p = argparse.ArgumentParser()
    p.add_argument("slug"); p.add_argument("assets"); p.add_argument("pics"); p.add_argument("out")
    p.add_argument("--how", default="plan"); p.add_argument("--no-short", action="store_true"); p.add_argument("--jobs", type=int, default=max(2, (os.cpu_count() or 2)))
    x = p.parse_args()
    a, k, out = (os.path.abspath(q) for q in (x.assets, x.pics, x.out))
    os.makedirs(out, exist_ok=True)
    how, t0 = x.how.split(), time.time()
    trial = "trial" in how
    keep = {}
    if trial:  # the plans that are there are put back afterwards
        keep = {n: open(EP(x.slug, n), encoding="utf-8").read() for n in ("plan.json", "short_plan.json") if os.path.exists(EP(x.slug, n))}
    try:
        if "ai" in how or not os.path.exists(EP(x.slug, "plan.json")):
            direct.direct(x.slug, a, k)
        if not x.no_short and ("ai" in how or not os.path.exists(EP(x.slug, "short_plan.json"))):
            direct.direct(x.slug, a, k, tall=True)
        rep = dict(how=x.how, film=one(x.slug, a, k, out, False, x.jobs))
        if not x.no_short:
            rep["short"] = one(x.slug, a, k, out, True, x.jobs)
        rep["thumbs"] = [os.path.basename(f) for f in thumbs(x.slug, k, out)]
        P = json.load(open(EP(x.slug, "plan.json"), encoding="utf-8"))
        rep.update(idea=P.get("idea"), by=P.get("by", "hand"), ruled=P.get("ruled", []), minutes=round((time.time() - t0) / 60, 1))
        json.dump(rep, open(os.path.join(out, "report.json"), "w"), indent=1, ensure_ascii=False)
        json.dump(rep, open(EP(x.slug, "trial_report.json" if trial else "report.json"), "w"), indent=1, ensure_ascii=False)
        if not trial:
            direct.remember(x.slug)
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
