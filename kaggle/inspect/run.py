"""Money & Machines - the final inspector. Runs ON Kaggle's free GPU (its own vision AI, no outside quota).

Downloads the finished film, its trailer Short and its thumbnails from the GitHub releases, runs studio/inspector.py
with LOCAL_VL=1, and leaves out/inspection.json for the conductor.
The workflow fills EPISODE, and passes the film's release tag in ONLY_LINES and the thumbnails' tag in ONLY_SHOTS.
The set pictures come from the film's Kaggle releases (data/state.json kaggle_tags, later ones win) and
episodes/<slug>/pick.json. A trial can name the releases: ONLY_LINES = "film-x-12|kaggle-film-x-68,kaggle-film-x-69";
then every take of every set is checked.
"""
import json
import os
import shutil
import subprocess
import urllib.request

EPISODE = None  # filled in by the workflow
ONLY_LINES = ""  # the film's release tag (film-<slug>-N)
ONLY_SHOTS = ""  # the thumbnails' release tag (thumbs-<slug>-N)
REPO = "niktailnest-collab/the-money-machine"
W = "/kaggle/working"
OUT = f"{W}/out"


def sh(cmd):
    subprocess.run(cmd, shell=True)


def fetch(tag, name, dest):
    """A file from a public GitHub release (None if it isn't there)."""
    try:
        urllib.request.urlretrieve(f"https://github.com/{REPO}/releases/download/{tag}/{name}", dest)
        return dest
    except Exception as e:
        print(f"no {name} in {tag}: {e}", flush=True)
        return None


def main():
    os.makedirs(OUT, exist_ok=True)
    sh("pip install -q -U bitsandbytes accelerate 'transformers>=4.57'")
    sh(f"rm -rf {W}/repo && git clone -q --depth 1 https://github.com/{REPO} {W}/repo")
    sb = json.load(open(f"{W}/repo/episodes/{EPISODE}/storyboard.json", encoding="utf-8"))
    d = f"{W}/media"
    os.makedirs(f"{d}/thumbs", exist_ok=True)
    os.makedirs(f"{d}/sets", exist_ok=True)
    film_tag, _, trial = ONLY_LINES.partition("|")
    film = fetch(film_tag, f"{sb['film']}.mp4", f"{d}/film.mp4")
    tl = fetch(film_tag, "timeline.json", f"{d}/timeline.json")
    short = fetch(film_tag, f"{sb['film']}_trailer_short.mp4", f"{d}/short.mp4")
    # the set pictures
    import zipfile
    try:
        state = json.load(open(f"{W}/repo/data/state.json"))["videos"][EPISODE]
        tags = trial.split(",") if trial else state.get("kaggle_tags") or [state.get("kaggle_tag")]
    except Exception:
        tags = trial.split(",") if trial else []
    pick = json.load(open(f"{W}/repo/episodes/{EPISODE}/pick.json")) if os.path.exists(
        f"{W}/repo/episodes/{EPISODE}/pick.json") else {}
    sets = [k for k, s in sb.get("shots", {}).items() if s.get("set")]
    files = {}
    for tag in [t for t in tags if t]:
        z = fetch(tag, "outputs.zip", f"{d}/k.zip")
        if not z:
            continue
        with zipfile.ZipFile(z) as zf:
            for n in zf.namelist():
                base = os.path.basename(n)
                if not (n.startswith("out/shots/") and base.endswith(".png")) or "_depth" in base:
                    continue
                sid, _, take = base[:-4].rpartition("_")
                if sid in sets and (trial or take == str(pick.get(sid, {}).get("take", 0))):
                    dest = f"{d}/sets/{tag}_{base}"
                    open(dest, "wb").write(zf.read(n))
                    if trial:
                        files.setdefault(sid, []).append(dest)
                    else:
                        files[sid] = dest  # (later releases win, as in the cut)
        os.remove(z)
    json.dump(files, open(f"{d}/sets.json", "w"))
    if ONLY_SHOTS:
        for n in (1, 2, 3):
            fetch(ONLY_SHOTS, f"thumbnail_{n}.jpg", f"{d}/thumbs/thumbnail_{n}.jpg") or \
                fetch(ONLY_SHOTS, f"thumbnail_{n}.png", f"{d}/thumbs/thumbnail_{n}.png")
    if not (film and tl):
        raise SystemExit("the film or its timeline is missing: nothing to inspect")
    env = dict(os.environ, LOCAL_VL="1", PYTHONPATH=f"{W}/repo")
    r = subprocess.run(["python", "studio/inspector.py", EPISODE, film, tl, short or "", f"{d}/thumbs",
                        f"{d}/sets.json"],
                       cwd=f"{W}/repo", env=env)
    src = f"{W}/repo/episodes/{EPISODE}/inspection.json"
    if r.returncode == 0 and os.path.exists(src):
        shutil.copy(src, f"{OUT}/inspection.json")
    shutil.rmtree(d, ignore_errors=True)
    shutil.rmtree(f"{W}/repo", ignore_errors=True)


if __name__ == "__main__":
    main()
