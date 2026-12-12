"""Runs ON Kaggle's free GPU: emotional voice comparison.
Same short script read by several free voices that allow business use:
- Kokoro (Apache-2.0): current baseline
- Chatterbox (Resemble AI, MIT): emotion "exaggeration" control + voice from a short reference clip
- Dia 1.6B (Nari Labs, Apache-2.0): two-speaker dialogue with laughs, sighs and pauses
Reference clips come from Kokoro voices (Apache-2.0), so no real person's voice is copied.
"""
import json
import os
import subprocess
import time
import traceback

OUT = "/kaggle/working/out"
os.makedirs(OUT, exist_ok=True)
STATS = {}
T0 = time.time()


def log(k, v):
    STATS[k] = v
    print(k, v, flush=True)
    json.dump(STATS, open(f"{OUT}/stats.json", "w"), indent=1)


def sh(cmd):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-2000:], r.stderr[-3000:], flush=True)
    return r.returncode == 0


# friendly, energetic narrator with personality + Dev with real emotion
NARR = [
    "Okay. Picture this. It's two in the morning, it's pouring outside... and Dev? Dev is still awake.",
    "He's got one idea. Just one. And honestly? About forty-one reasons to give up.",
]
DEV = "If this works... I never, ever have to go back to that office."
NARR_END = "Spoiler alert: it worked. And how it worked? That's the crazy part."
LINES = [("narr", NARR[0]), ("narr", NARR[1]), ("dev", DEV), ("narr", NARR_END)]

import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402


def join(parts, sr, gap=0.45):
    z = np.zeros(int(gap * sr), np.float32)
    out = []
    for p in parts:
        out += [np.asarray(p, np.float32).reshape(-1), z]
    return np.concatenate(out)


# ---- 1) Kokoro baseline + reference clips for the cloning models
t = time.time()
sh("pip install -q kokoro-onnx soundfile")
sh("wget -q https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx "
   "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin")
from kokoro_onnx import Kokoro  # noqa: E402

k = Kokoro("kokoro-v1.0.onnx", "voices-v1.0.bin")
VOX = {"narr": "am_puck", "dev": "am_liam"}
parts = []
for who, text in LINES:
    a, sr = k.create(text, voice=VOX[who], speed=1.0, lang="en-us")
    parts.append(a)
REF_TEXT = ("Hey! So here's the thing, nobody tells you about starting something new. It's messy, it's loud, "
            "and honestly, it's kind of amazing. You ready? Let's go!")
for name, voice in (("ref_narr_male", "am_puck"), ("ref_narr_female", "af_bella"), ("ref_dev", "am_liam")):
    a, sr = k.create(REF_TEXT, voice=voice, speed=1.0, lang="en-us")
    sf.write(f"{OUT}/{name}.wav", a, sr)
log("kokoro_s", round(time.time() - t, 1))

# ---- 2) Chatterbox in its own clean environment (its pinned libraries clash with Kaggle's)
t = time.time()
ok = sh("pip install -q uv && uv venv /kaggle/working/cbenv --python 3.11 && "
        "uv pip install --python /kaggle/working/cbenv/bin/python chatterbox-tts soundfile")
log("chatterbox_install_ok", ok)
log("chatterbox_install_s", round(time.time() - t, 1))
CB = r"""
import json, sys, time, numpy as np, soundfile as sf, torch
from chatterbox.tts import ChatterboxTTS
OUT = "/kaggle/working/out"
LINES = json.loads(sys.argv[1])
m = ChatterboxTTS.from_pretrained(device="cuda")
cfgs = [("2_chatterbox_default_calm", None, None, 0.5, 0.5),
        ("3_chatterbox_default_energetic", None, None, 0.85, 0.3),
        ("4_chatterbox_male_narrator", "ref_narr_male", "ref_dev", 0.75, 0.35),
        ("5_chatterbox_female_narrator", "ref_narr_female", "ref_dev", 0.75, 0.35),
        ("7_chatterbox_male_narrator_hype", "ref_narr_male", "ref_dev", 1.0, 0.25)]
for name, nref, dref, ex, cfg in cfgs:
    t = time.time(); parts = []
    for who, text in LINES:
        ref = nref if who == "narr" else dref
        kw = {"exaggeration": ex if who == "narr" else min(ex + 0.1, 1.0), "cfg_weight": cfg}
        if ref: kw["audio_prompt_path"] = f"{OUT}/{ref}.wav"
        parts += [m.generate(text, **kw).squeeze().cpu().numpy(), np.zeros(int(0.45 * m.sr), np.float32)]
    sf.write(f"{OUT}/{name}.wav", np.concatenate(parts), m.sr)
    print(name, round(time.time() - t, 1), flush=True)
"""
open("/kaggle/working/cb_run.py", "w").write(CB)
t = time.time()
env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONSTARTUP")}
env["PYTHONNOUSERSITE"] = "1"
r = subprocess.run(["/kaggle/working/cbenv/bin/python", "-s", "/kaggle/working/cb_run.py", json.dumps(LINES)],
                   capture_output=True, text=True, timeout=40 * 60, env=env)
print(r.stdout[-3000:], r.stderr[-4000:], flush=True)
log("chatterbox_ok", r.returncode == 0)
log("chatterbox_err", r.stderr[-800:] if r.returncode else "")
log("chatterbox_s", round(time.time() - t, 1))
log("total_s", round(time.time() - T0, 1))
