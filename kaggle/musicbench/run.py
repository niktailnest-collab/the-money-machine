"""Money & Machines - can ACE-Step 1.5 (MIT, outputs usable commercially) make the film's background music on
Kaggle's T4? Runs ON Kaggle. Writes out/<mood>.wav for a few documentary moods + out/stats.json.
"""
import inspect
import json
import os
import subprocess
import sys
import time

EPISODE = None  # unused
ONLY_LINES = ""
ONLY_SHOTS = ""
W = "/kaggle/working"
OUT = f"{W}/out"
SRC = "/tmp/ace"  # outside /kaggle/working, so the big model files are not part of the outputs
MOODS = {
    "intro": "warm cinematic documentary underscore, soft felt piano, light strings, gentle pulse, hopeful, 84 bpm, "
             "instrumental, no vocals, background music for narration",
    "grind": "focused lo-fi hip hop underscore, mellow Rhodes, soft brushed drums, subtle bass, late-night coding "
             "mood, 78 bpm, instrumental, no vocals",
    "tension": "tense minimal documentary underscore, low pulsing synth, ticking percussion, muted strings, "
               "uncertain, 90 bpm, instrumental, no vocals",
    "low": "melancholic sparse piano and cello, slow, reflective, quiet, 66 bpm, instrumental, no vocals",
    "hype": "uplifting modern electronic documentary score, driving drums, bright synth arps, triumphant build, "
            "120 bpm, instrumental, no vocals",
}
SCRIPT = r'''
import inspect, json, sys, time
sys.path.insert(0, "%(src)s")
from acestep.handler import AceStepHandler
from acestep.llm_inference import LLMHandler
from acestep.inference import GenerationParams, GenerationConfig, generate_music
stats = {}
t = time.time()
dit = AceStepHandler()
kw = dict(project_root="%(src)s", config_path="acestep-v15-turbo", device="cuda")
sig = inspect.signature(dit.initialize_service).parameters
if "offload_to_cpu" in sig: kw["offload_to_cpu"] = False
print("dit init", dit.initialize_service(**{k: v for k, v in kw.items() if k in sig}), flush=True)
llm = LLMHandler()
lsig = inspect.signature(llm.initialize).parameters
lkw = dict(checkpoint_dir="%(src)s/checkpoints", lm_model_path="acestep-5Hz-lm-0.6B", backend="pt", device="cuda")
print("lm init", llm.initialize(**{k: v for k, v in lkw.items() if k in lsig}), flush=True)
stats["init_s"] = round(time.time() - t, 1)
moods = json.load(open("%(w)s/moods.json"))
gsig = inspect.signature(generate_music).parameters
print("generate_music params:", list(gsig), flush=True)
for mood, cap in moods.items():
    t = time.time()
    p = GenerationParams(caption=cap, lyrics="[Instrumental]", instrumental=True, duration=75, inference_steps=8, seed=7)
    try:
        p.shift = 3.0
    except Exception:
        pass
    c = GenerationConfig(batch_size=1, audio_format="wav")
    args = {}
    for name in gsig:
        if name in ("dit_handler", "handler", "dit"): args[name] = dit
        elif name in ("llm_handler", "llm", "lm_handler"): args[name] = llm
        elif name in ("params", "generation_params"): args[name] = p
        elif name in ("config", "generation_config"): args[name] = c
        elif name == "save_dir": args[name] = "%(out)s/" + mood
    try:
        r = generate_music(**args)
        paths = [a.get("path") for a in getattr(r, "audios", [])]
        stats[mood] = {"s": round(time.time() - t, 1), "paths": paths}
    except Exception as e:
        stats[mood] = {"error": type(e).__name__ + " " + str(e)[:400]}
    print(mood, stats[mood], flush=True)
json.dump(stats, open("%(out)s/stats_gen.json", "w"), indent=1)
'''


def sh(cmd, **k):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, **k)
    print(cmd[:100], "->", r.returncode, (r.stdout + r.stderr)[-1500:], flush=True)
    return r


def main():
    os.makedirs(OUT, exist_ok=True)
    stats = {"gpus": sh("nvidia-smi --query-gpu=name,memory.total --format=csv").stdout}
    t0 = time.time()
    sh("pip install -q uv")
    sh(f"git clone -q --depth 1 https://github.com/ACE-Step/ACE-Step-1.5.git {SRC}")
    r = sh(f"cd {SRC} && uv sync", timeout=3000)
    stats["install_s"] = round(time.time() - t0)
    stats["install_rc"] = r.returncode
    json.dump(MOODS, open(f"{W}/moods.json", "w"))
    open(f"{W}/gen.py", "w").write(SCRIPT % {"src": SRC, "w": W, "out": OUT})
    t1 = time.time()
    g = sh(f"cd {SRC} && uv run python {W}/gen.py", timeout=5400)
    stats["gen_wall_s"] = round(time.time() - t1)
    stats["gen_tail"] = (g.stdout + g.stderr)[-3000:]
    json.dump(stats, open(f"{OUT}/stats.json", "w"), indent=1)


if __name__ == "__main__":
    main()
