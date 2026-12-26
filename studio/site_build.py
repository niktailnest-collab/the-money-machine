"""Builds the owner's studio website (GitHub Pages): the page in site/ plus small review copies of whatever is
waiting for the owner right now (film, Shorts, thumbnails, cast faces and voices).

python studio/site_build.py <out_dir>          (run by .github/workflows/site.yml; the conductor starts it)

Nothing is kept: each build replaces the whole site, so a video's review copies disappear once it no longer waits
for the owner. The originals stay in their GitHub releases. Live status (steps, queue, Shorts calendar) is not
built in: the page reads data/state.json and data/shorts_queue.json straight from the repository when opened.
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.environ.get("GITHUB_REPOSITORY", "niktailnest-collab/the-money-machine")


def download(tag, patterns, dest):
    os.makedirs(dest, exist_ok=True)
    args = ["gh", "release", "download", tag, "--repo", REPO, "-D", dest, "--clobber"]
    for p in patterns:
        args += ["-p", p]
    subprocess.run(args, check=True)


def review_copy(src, dst, height):
    """Small, quick-to-stream copy for watching on a phone (the original stays in the release)."""
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-vf", f"scale=-2:{height}", "-c:v", "libx264",
                    "-preset", "veryfast", "-crf", "27", "-c:a", "aac", "-b:a", "112k", "-movflags", "+faststart",
                    dst], check=True)


def film_review(slug, v, d, tmp):
    sb = json.load(open(os.path.join(ROOT, "episodes", slug, "storyboard.json"), encoding="utf-8"))
    e = {"shorts": []}
    download(v["film_tag"], [f"{sb['film']}*.mp4", "description.txt", "*timeline.json"], tmp)
    for f in sorted(glob.glob(os.path.join(tmp, "*.mp4"))):
        name = os.path.basename(f)
        if name == f"{sb['film']}.mp4":
            review_copy(f, os.path.join(d, "film.mp4"), 720)
            e["film"] = "film.mp4"
        elif "short" in name:
            out = name.replace(sb["film"] + "_", "")
            review_copy(f, os.path.join(d, out), 1280)
            e["shorts"].append({"file": out, "label": "The Short" if "trailer" in out else "Extra Short"})
    if os.path.exists(os.path.join(tmp, "description.txt")):
        e["description"] = open(os.path.join(tmp, "description.txt"), encoding="utf-8").read()
    tl = os.path.join(tmp, "short_timeline.json" if v.get("kind") == "doc_short" else "timeline.json")
    if sb.get("style") == "documentary" and os.path.exists(tl):  # (the title or text may have been changed after the cut)
        sys.path.insert(0, ROOT)
        from studio import describe
        try:
            e["description"] = describe.build(slug, tl)
        except (OSError, KeyError, ValueError) as ex:
            print(f"[site] {slug}: the description as it was at the cut ({type(ex).__name__})", flush=True)
    if v.get("thumbs_tag"):
        download(v["thumbs_tag"], ["thumbnail_*.png"], tmp)
        ch_p = os.path.join(ROOT, "episodes", slug, "thumb_choice.json")
        ch = json.load(open(ch_p)) if os.path.exists(ch_p) else {}
        picked = sb.get("thumbnail_pick") or ch.get("chosen")
        e["thumbs"] = []
        for f in sorted(glob.glob(os.path.join(tmp, "thumbnail_*.png"))):
            n = int(os.path.basename(f)[10:-4])
            shutil.copy(f, os.path.join(d, os.path.basename(f)))
            o = next((x for x in ch.get("options", []) if x.get("n") == n), {})
            e["thumbs"].append({"n": n, "file": os.path.basename(f), "chosen": n == picked,
                                "label": o.get("words") or o.get("layout", "")})
        e["thumb_why"] = (ch.get("judge") or {}).get("why", "")
    return e


def cast_review(slug, v, d, tmp):
    download(v["cast_tag"], ["outputs.zip"], tmp)
    z = zipfile.ZipFile(os.path.join(tmp, "outputs.zip"))
    names = set(z.namelist())
    sys.path.insert(0, ROOT)
    from studio.conductor import needs_casting
    e = {"cast": {}}
    for cid in needs_casting(slug):
        faces, voices = [], []
        for k in range(6):
            src = f"out/faces/{cid}_{k}.png"
            if src in names:
                open(os.path.join(d, f"{cid}_face{k + 1}.png"), "wb").write(z.read(src))
                faces.append(f"{cid}_face{k + 1}.png")
        for k, tag in enumerate(("", "_b", "_c"), 1):
            src = next((n for n in (f"out/voice/test_{cid}{tag}.wav", f"out/voice/ref_{cid}{tag}.wav") if n in names),
                       None)
            if src:
                wav = os.path.join(tmp, f"{cid}_{k}.wav")
                open(wav, "wb").write(z.read(src))
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-b:a", "96k",
                                os.path.join(d, f"{cid}_voice{k}.mp3")], check=True)
                voices.append(f"{cid}_voice{k}.mp3")
        e["cast"][cid] = {"faces": faces, "voices": voices}
    return e


def main(out):
    if os.path.exists(out):
        shutil.rmtree(out)
    shutil.copytree(os.path.join(ROOT, "site"), out)
    st = json.load(open(os.path.join(ROOT, "data", "state.json")))
    index = {}
    for slug, v in st.get("videos", {}).items():
        if not v.get("waiting"):
            continue
        d, tmp = os.path.join(out, "review", slug), os.path.join("/tmp", "site_dl", slug)
        os.makedirs(d, exist_ok=True)
        try:
            if v["step"] == "film_review" and v.get("film_tag"):
                index[slug] = film_review(slug, v, d, tmp)
            elif v["step"] == "clip_review" and v.get("clip_tag"):
                download(v["clip_tag"], ["*_short_*.mp4"], tmp)
                index[slug] = {"shorts": []}
                for f in sorted(glob.glob(os.path.join(tmp, "*_short_*.mp4"))):
                    review_copy(f, os.path.join(d, os.path.basename(f)), 1280)
                    index[slug]["shorts"].append({"file": os.path.basename(f), "label": "Best moment (from viewers)"})
            elif v["step"] == "cast_review" and v.get("cast_tag"):
                index[slug] = cast_review(slug, v, d, tmp)
        except Exception as ex:  # one broken review must not stop the website
            print(f"[site] {slug}: {type(ex).__name__} {ex}", flush=True)
            index[slug] = {"error": f"Couldn't prepare the review files ({type(ex).__name__}). The originals are "
                                    f"in the GitHub release."}
        shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(os.path.join(out, "review"), exist_ok=True)
    json.dump(index, open(os.path.join(out, "review", "index.json"), "w"), indent=1)
    print(f"[site] built {out}: reviews for {', '.join(index) or 'nothing'}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "_site")
