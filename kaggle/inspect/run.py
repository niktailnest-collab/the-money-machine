"""Money & Machines - the final inspector. Runs ON Kaggle's free GPU (its own vision AI, no outside quota).

Downloads the finished film, its trailer Short and its thumbnails from the GitHub releases, runs studio/inspector.py
with LOCAL_VL=1, and leaves out/inspection.json for the conductor.
The workflow fills EPISODE, and passes the film's release tag in ONLY_LINES and the thumbnails' tag in ONLY_SHOTS.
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
    film = fetch(ONLY_LINES, f"{sb['film']}.mp4", f"{d}/film.mp4")
    tl = fetch(ONLY_LINES, "timeline.json", f"{d}/timeline.json")
    short = fetch(ONLY_LINES, f"{sb['film']}_trailer_short.mp4", f"{d}/short.mp4")
    if ONLY_SHOTS:
        for n in (1, 2, 3):
            fetch(ONLY_SHOTS, f"thumbnail_{n}.jpg", f"{d}/thumbs/thumbnail_{n}.jpg") or \
                fetch(ONLY_SHOTS, f"thumbnail_{n}.png", f"{d}/thumbs/thumbnail_{n}.png")
    if not (film and tl):
        raise SystemExit("the film or its timeline is missing: nothing to inspect")
    env = dict(os.environ, LOCAL_VL="1", PYTHONPATH=f"{W}/repo")
    r = subprocess.run(["python", "studio/inspector.py", EPISODE, film, tl, short or "", f"{d}/thumbs"],
                       cwd=f"{W}/repo", env=env)
    src = f"{W}/repo/episodes/{EPISODE}/inspection.json"
    if r.returncode == 0 and os.path.exists(src):
        shutil.copy(src, f"{OUT}/inspection.json")
    shutil.rmtree(d, ignore_errors=True)
    shutil.rmtree(f"{W}/repo", ignore_errors=True)


if __name__ == "__main__":
    main()
