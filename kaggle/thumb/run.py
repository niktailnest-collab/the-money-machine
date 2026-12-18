"""Money & Machines - thumbnail painter. Runs ON Kaggle's free GPU.

Reads episodes/<EPISODE>/thumbnail.json (written by studio/thumb_plan.py) and paints each item in "paint":
  {"id": "a_char", "kind": "char", "who": "tony", "prompt": "...", "w": 1024, "h": 1024, "takes": 4}
  kind "char"   -> a character painted with their approved face (char_bank/<who>.png), then cut out (transparent PNG)
  kind "object" -> an object painted alone, then cut out
  kind "bg"     -> a background plate, no people
Same model and face method as the film, so the character looks like the one in the video - but posed, lit and
framed for a thumbnail instead of taken from a frame.
"""
import json
import sys
import os
import subprocess
import time
import urllib.request

EPISODE = None  # filled in by the workflow
ONLY_LINES = ""  # unused (the workflow fills it for every job)
ONLY_SHOTS = ""  # unused
REPO_RAW = "https://raw.githubusercontent.com/niktailnest-collab/the-money-machine/main"
STYLE = ("anime key visual, cel shaded, crisp clean line art, vibrant saturated colours, dramatic cinematic lighting, "
         "high detail, beautiful anime illustration, sharp focus")
NEG = ("bad anatomy, extra arms, extra hands, extra fingers, missing fingers, deformed hands, mutated, disfigured face, "
       "two heads, duplicate person, crowd, blurry, lowres, text, letters, words, watermark, logo, signature, "
       "realistic photo, 3d render, cropped head, out of frame")


def main():
    """EPISODE may be several slugs separated by commas (painted one after another in one GPU session)."""
    t0 = time.time()
    stats = {}
    subprocess.run("pip install -q -U git+https://github.com/huggingface/diffusers transformers accelerate "
                   "safetensors bitsandbytes sentencepiece rembg onnxruntime", shell=True)
    urllib.request.urlretrieve(f"{REPO_RAW}/kaggle/common/painter.py", "/kaggle/working/painter.py")
    sys.path.insert(0, "/kaggle/working")
    import torch
    from painter import Painter
    from PIL import Image
    dev = "cuda:0"
    pipe = Painter(gpu=0)  # Z-Image Turbo, the same painter as the films
    enc = None
    blank = None
    for ep in EPISODE.split(","):
        with urllib.request.urlopen(f"{REPO_RAW}/episodes/{ep}/thumbnail.json") as r:
            plan = json.loads(r.read().decode("utf-8"))
        OUT = f"/kaggle/working/out/{ep}"
        os.makedirs(f"{OUT}/thumb", exist_ok=True)
        json.dump(plan, open(f"{OUT}/thumbnail.json", "w"), indent=1)
        faces = {}
        for w, c in plan["chars"].items():
            p = f"/kaggle/working/face_{w}.png"
            urllib.request.urlretrieve(f"{REPO_RAW}/char_bank/{c['face']}", p)
            faces[w] = face_crop(Image.open(p).convert("RGB"))
            faces[w].save(f"{OUT}/face_{w}.png")
        paint(pipe, plan, faces, blank, OUT, stats, t0, torch, dev)
    pipe.free()
    torch.cuda.empty_cache()
    # cut out characters and objects (transparent background) so they can be placed exactly where they belong
    try:
        from rembg import new_session, remove
        try:  # BiRefNet (MIT) cuts objects without the halos isnet left (audit, 15 Dec 2026)
            obj = new_session("birefnet-general")
        except Exception:
            obj = new_session("isnet-general-use")
        sess = {"char": new_session("isnet-anime"), "object": obj}
    except Exception as e:  # cutouts can also be made later on GitHub (studio/thumbnail.py)
        print("rembg unavailable:", e, flush=True)
        sess = {}
    for ep in EPISODE.split(","):
        OUT = f"/kaggle/working/out/{ep}"
        plan = json.load(open(f"{OUT}/thumbnail.json"))
        for f in sorted(os.listdir(f"{OUT}/thumb")):
            iid = f.rsplit("_", 1)[0]
            kind = next((x["kind"] for x in plan["paint"] if x["id"] == iid), "bg")
            if kind in sess and f.endswith(".png"):
                remove(Image.open(f"{OUT}/thumb/{f}"), session=sess[kind]).save(f"{OUT}/thumb/{f[:-4]}_cut.png")
    # build the thumbnails right here, judged by the GPU's own vision AI (no outside quota)
    W = "/kaggle/working"
    try:
        subprocess.run("pip install -q -U bitsandbytes accelerate 'transformers>=4.57' 'opencv-python-headless<5'",
                       shell=True)
        subprocess.run(f"rm -rf {W}/repo && git clone -q --depth 1 https://github.com/niktailnest-collab/"
                       f"the-money-machine {W}/repo", shell=True)
        env = dict(os.environ, LOCAL_VL="1", PYTHONPATH=f"{W}/repo")
        for ep in EPISODE.split(","):
            OUT = f"{W}/out/{ep}"
            subprocess.run(f"cd {W}/repo && python studio/thumbnail.py {ep} {OUT} {OUT}/built && "
                           f"cp episodes/{ep}/thumb_choice.json {OUT}/built/", shell=True, env=env)
        subprocess.run(f"rm -rf {W}/repo", shell=True)
    except Exception as e:  # GitHub builds them instead
        print("building on the GPU failed:", e, flush=True)
    stats["total_s"] = round(time.time() - t0, 1)
    json.dump(stats, open("/kaggle/working/out/stats.json", "w"))


def face_crop(im):
    """Only the face goes to the face adapter, so the reference photo's light and background don't leak into the
    thumbnail (which needs its own expression, light and pose)."""
    import cv2
    import numpy as np
    try:
        casc = "/kaggle/working/lbpcascade_animeface.xml"
        if not os.path.exists(casc):
            urllib.request.urlretrieve("https://raw.githubusercontent.com/nagadomi/lbpcascade_animeface/master/"
                                       "lbpcascade_animeface.xml", casc)
        g = cv2.equalizeHist(cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2GRAY))
        f = cv2.CascadeClassifier(casc).detectMultiScale(g, 1.1, 5, minSize=(96, 96))
        x, y, w, h = max(f, key=lambda r: r[2] * r[3])
        m = int(0.35 * w)
        box = (max(0, x - m), max(0, y - int(0.55 * h)), min(im.width, x + w + m), min(im.height, y + h + int(0.3 * h)))
    except Exception as e:  # no face found: the upper middle of a head-and-shoulders reference
        print("face crop fallback:", e, flush=True)
        box = (int(im.width * 0.2), int(im.height * 0.02), int(im.width * 0.8), int(im.height * 0.62))
    return im.crop(box).resize((512, 512))


def paint(pipe, plan, faces, blank, OUT, stats, t0, torch, dev):
    """pipe is the shared Painter (kaggle/common/painter.py); characters come from their written description."""
    seed = plan.get("seed", 7100)
    for i, it in enumerate(plan["paint"]):
        who = it.get("who")
        pr = it["prompt"]
        if who:
            pr = pr.replace("{" + who + "}", plan["chars"][who]["desc"]) + ", a single person, solo"
        for k in range(it.get("takes", 4)):
            pipe.paint(pr, seed + 41 * i + k, people=it["kind"] != "bg" and it["kind"] != "object" or bool(who),
                       w=it.get("w", 1024), h=it.get("h", 1024)).save(f"{OUT}/thumb/{it['id']}_{k}.png")
        stats[plan["slug"] + ":" + it["id"]] = round(time.time() - t0, 1)
        print(it["id"], round(time.time() - t0, 1), flush=True)


if __name__ == "__main__":
    main()
