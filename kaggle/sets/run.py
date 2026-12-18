"""Money & Machines - empty sets for the puppet style. Runs ON Kaggle's free GPUs.

Reads episodes/<EPISODE>/sets.json from the repo ({"style": optional style line, "sets": {set_id: prompt}}) and
paints each set once, with no people in it (the characters are drawn by the studio's own puppet renderer), at
1664x928. Output: out/sets/<set_id>.png.
"""
import json
import os
import subprocess
import time
import urllib.request

EPISODE = None  # filled in by the workflow
ONLY_LINES = ""
ONLY_SHOTS = ""
REPO_RAW = "https://raw.githubusercontent.com/niktailnest-collab/the-money-machine/main"
OUT = "/kaggle/working/out"
SET_STYLE = ("Background art for a premium modern 2D animated series: clean shapes, rich but soft colours, painterly "
             "gradients, gentle texture, cinematic depth and lighting, wide establishing composition with open floor "
             "space in the middle for characters. ")


def main():
    os.makedirs(f"{OUT}/sets", exist_ok=True)
    t0 = time.time()
    subprocess.run("pip install -q -U git+https://github.com/huggingface/diffusers bitsandbytes accelerate "
                   "transformers", shell=True)
    urllib.request.urlretrieve(f"{REPO_RAW}/kaggle/common/painter.py", "/kaggle/working/painter.py")
    import sys
    sys.path.insert(0, "/kaggle/working")
    from painter import Painter
    with urllib.request.urlopen(f"{REPO_RAW}/episodes/{EPISODE}/sets.json") as r:
        cfg = json.loads(r.read().decode("utf-8"))
    only = {s.strip() for s in ONLY_SHOTS.split(",") if s.strip() and s.strip() != "none"}
    P = Painter(gpu=0)
    style = cfg.get("style", SET_STYLE)
    for i, (sid, prompt) in enumerate(cfg["sets"].items()):
        if only and sid not in only:
            continue
        t = time.time()
        P.paint(style + prompt, 9000 + i * 17, people=False, w=1664, h=928).save(f"{OUT}/sets/{sid}.png")
        print(sid, round(time.time() - t, 1), flush=True)
    json.dump({"total_s": round(time.time() - t0)}, open(f"{OUT}/stats.json", "w"))


if __name__ == "__main__":
    main()
