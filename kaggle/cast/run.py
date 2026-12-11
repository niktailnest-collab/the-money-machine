"""Money & Machines - casting job for any episode. Runs ON Kaggle's free GPUs.

For every character in episodes/<EPISODE>/storyboard.json that still needs casting ("cast" set, no face/voice):
paints 6 reference portraits from its face_prompt, lets Dia 1.6B (Apache-2.0) invent 12 new voices for it and keeps
the 3 that best fit its gender/age by pitch, and has each of those read one of its real lines with Chatterbox.
The owner (or the picker) then chooses a face and a voice. The workflow fills in EPISODE from line 2 of kaggle/RUN.
"""
import json
import os
import urllib.request

EPISODE = None  # filled in by the workflow
ONLY_LINES = ""  # unused here
ONLY_SHOTS = ""  # unused here
REPO_RAW = "https://raw.githubusercontent.com/niktailnest-collab/the-money-machine/main"
ANIME = ("anime film still, cel shaded characters, highly detailed painted background, cinematic lighting, "
         "soft colours, beautiful anime illustration")
NEG = ("bad anatomy, extra arms, extra hands, extra fingers, missing fingers, deformed hands, mutated, "
       "disfigured face, two heads, duplicate person, crowd, blurry, lowres, text, watermark, logo, signature, "
       "realistic photo, 3d render")
SEEDS = 12


def to_cast():
    with urllib.request.urlopen(f"{REPO_RAW}/episodes/{EPISODE}/storyboard.json") as r:
        sb = json.loads(r.read().decode("utf-8"))
    faces, cast, tests = {}, {}, {}
    for cid, c in sb["chars"].items():
        if not c.get("cast") or (c.get("face") and c.get("voice")):
            continue
        brief = c["cast"].get("voice_brief", "").lower()
        female = any(w in brief for w in ("woman", "female", "girl", "she "))
        rng = (180, 340) if female else (90, 150)
        mine = [l for l in sb["lines"] if l["spk"] == cid and not l.get("inner")] or \
               [l for l in sb["lines"] if l["spk"] == cid]
        if not mine:
            continue
        sample = " ".join(l["text"] for l in mine[:3])[:220]
        faces[cid] = (f"{ANIME}, close-up portrait of {c.get('desc', '')}, front view, "
                      f"{c['cast'].get('face_prompt', '')}, simple light background")
        cast[cid] = (f"[S1] {sample}", rng)
        best = max(mine, key=lambda l: l.get("ex", 0.5))
        tests[cid] = (best["text"], best.get("ex", 0.6), best.get("cfg", 0.4))
    return faces, cast, tests


CAST_SCRIPT = r'''
import json, sys, numpy as np, soundfile as sf, torch, librosa
from dia.model import Dia
OUT = sys.argv[1]; cast = json.loads(open(sys.argv[2]).read())
m = Dia.from_pretrained("nari-labs/Dia-1.6B-0626", compute_dtype="float16")
info = {}
for name, (text, (lo, hi)) in cast.items():
    best = None; ranked = []
    for seed in range(int(sys.argv[3]) if len(sys.argv) > 3 else 8):
        torch.manual_seed(1000 + seed); np.random.seed(1000 + seed)
        a = np.asarray(m.generate(text, use_torch_compile=False, verbose=False), np.float32).reshape(-1)
        sf.write(f"{OUT}/cand_{name}_{seed}.wav", a, 44100)
        y = librosa.resample(a, orig_sr=44100, target_sr=16000)
        f0, vf, _ = librosa.pyin(y, fmin=70, fmax=400, sr=16000)
        f0 = f0[~np.isnan(f0)]
        med = float(np.median(f0)) if len(f0) > 20 else 0.0
        dur = len(a) / 44100
        mid = (lo + hi) / 2
        score = -abs(med - mid) if lo <= med <= hi else -1000 - abs(med - mid)
        if not 3.0 < dur < 14.0: score -= 2000
        info[f"{name}_{seed}"] = {"f0": round(med, 1), "dur": round(dur, 1), "score": round(score, 1)}
        print(name, seed, info[f"{name}_{seed}"], flush=True)
        ranked.append((score, seed, a))
        if best is None or score > best[0]: best = (score, seed, a)
    ranked.sort(key=lambda r: -r[0])
    for tag, r in zip(("", "_b", "_c"), ranked[:3]):
        sf.write(f"{OUT}/ref_{name}{tag}.wav", r[2], 44100)
    info[f"pick_{name}"] = [r[1] for r in ranked[:3]]
    json.dump(info, open(f"{OUT}/casting.json", "w"), indent=1)
'''

CB_SCRIPT = r'''
import difflib, json, re, sys, time, numpy as np, soundfile as sf, torch
from chatterbox.tts import ChatterboxTTS
from transformers import pipeline
OUT = sys.argv[1]
jobs = json.loads(open(sys.argv[2]).read())
m = ChatterboxTTS.from_pretrained(device="cuda")
asr = pipeline("automatic-speech-recognition", model="openai/whisper-small.en", device=0)
norm = lambda s: re.sub(r"[^a-z0-9 ]", " ", s.lower()).split()
qc = {}
for j in jobs:
    t = time.time(); best = None
    for take in range(3):
        torch.manual_seed(100 + take)
        a = m.generate(j["text"], audio_prompt_path=j["ref"], exaggeration=j["ex"], cfg_weight=j["cfg"])
        a = a.squeeze().cpu().numpy().astype(np.float32)
        dur = len(a) / m.sr
        heard = asr({"raw": a, "sampling_rate": m.sr})["text"]
        score = difflib.SequenceMatcher(None, norm(j["text"]), norm(heard)).ratio()
        if dur > len(j["text"].split()) / 1.2 + 2:
            score -= 0.5
        if best is None or score > best[0]:
            best = (score, a, heard, take)
        if score > 0.97:
            break
    sf.write(f"{OUT}/{j['name']}.wav", best[1], m.sr)
    qc[j["name"]] = {"score": round(best[0], 3), "heard": best[2], "take": best[3], "s": round(time.time() - t, 1)}
    print(j["name"], qc[j["name"]], flush=True)
    json.dump(qc, open(f"{OUT}/qc.json", "w"), indent=1)
'''


def main():
    FACES, CAST, TEST_LINES = to_cast()
    if not CAST:
        print('nothing to cast', flush=True)
        return
    import subprocess
    import time
    W = "/kaggle/working"
    OUT = f"{W}/out"
    os.makedirs(f"{OUT}/voice", exist_ok=True)
    os.makedirs(f"{OUT}/faces", exist_ok=True)
    stats, t0 = {}, time.time()

    def log(k, v):
        stats[k] = v
        print(k, v, flush=True)
        json.dump(stats, open(f"{OUT}/stats.json", "w"), indent=1)

    def sh(cmd):
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        if r.returncode:
            print(r.stdout[-2000:], r.stderr[-3000:], flush=True)
        return r.returncode == 0

    ok = sh(f"pip install -q uv && uv venv {W}/diaenv --python 3.11 && "
            f"uv pip install --python {W}/diaenv/bin/python git+https://github.com/nari-labs/dia.git librosa soundfile "
            f"'setuptools<81' && uv venv {W}/cbenv --python 3.11 && "
            f"uv pip install --python {W}/cbenv/bin/python chatterbox-tts soundfile 'setuptools<81'")
    log("voice_install", ok)
    json.dump(CAST, open(f"{W}/cast.json", "w"))
    open(f"{W}/cast.py", "w").write(CAST_SCRIPT)
    open(f"{W}/cb_run.py", "w").write(CB_SCRIPT)
    jobs = [{"name": f"test_{c}{v}", "text": t, "ex": ex, "cfg": cfg, "ref": f"{OUT}/voice/ref_{c}{v}.wav"}
            for c, (t, ex, cfg) in TEST_LINES.items() for v in ("", "_b", "_c")]
    json.dump(jobs, open(f"{W}/cb_jobs.json", "w"))
    import torch
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONSTARTUP")}
    env["PYTHONNOUSERSITE"] = "1"
    env["CUDA_VISIBLE_DEVICES"] = "1" if torch.cuda.device_count() > 1 else "0"
    vlog = open(f"{OUT}/voice/voice.log", "w")
    vp = subprocess.Popen(f"{W}/diaenv/bin/python -s {W}/cast.py {OUT}/voice {W}/cast.json {SEEDS} && "
                          f"{W}/cbenv/bin/python -s {W}/cb_run.py {OUT}/voice {W}/cb_jobs.json", shell=True,
                          stdout=vlog, stderr=subprocess.STDOUT, env=env) if ok else None

    sh("pip install -q -U diffusers transformers accelerate safetensors")
    from diffusers import DPMSolverMultistepScheduler, StableDiffusionXLPipeline
    pipe = StableDiffusionXLPipeline.from_pretrained("stabilityai/stable-diffusion-xl-base-1.0", torch_dtype=torch.float16,
                                                     variant="fp16").to("cuda:0")
    pipe.scheduler = DPMSolverMultistepScheduler.from_config(pipe.scheduler.config, use_karras_sigmas=True)
    pipe.set_progress_bar_config(disable=True)
    for name, pr in FACES.items():
        for k in range(6):
            pipe(pr, negative_prompt=NEG, width=1024, height=1024, num_inference_steps=30, guidance_scale=6.0,
                 generator=torch.Generator("cuda:0").manual_seed(2000 + 17 * k)).images[0].save(
                f"{OUT}/faces/{name}_{k}.png")
        log(f"faces_{name}", round(time.time() - t0, 1))
    if vp is not None:
        try:
            vp.wait(timeout=3 * 3600)
        except subprocess.TimeoutExpired:
            vp.kill()
        log("voices_rc", vp.returncode)
    vlog.close()
    print(open(f"{OUT}/voice/voice.log").read()[-3000:], flush=True)
    for f in os.listdir(f"{OUT}/voice"):  # keep only the top-3 refs, their test lines and the logs
        if f.startswith("cand_"):
            os.remove(f"{OUT}/voice/{f}")
    log("total_s", round(time.time() - t0, 1))
    sh(f"rm -rf {W}/diaenv {W}/cbenv /root/.cache/uv {W}/*.py {W}/*.json")


if __name__ == "__main__":
    main()
