"""Money & Machines - generic film job. Runs ON Kaggle's free GPUs.

Reads episodes/<EPISODE>/storyboard.json from the repo, paints every shot (4 takes each, faces from char_bank/) and
speaks every line with the voices in voice_bank/ (3 takes each, checked by Whisper). The workflow fills in EPISODE
from line 2 of kaggle/RUN. Optional ONLY_LINES / ONLY_SHOTS (comma lists, kaggle/RUN lines 3 and 4) redo just those.
"""
import json
import os
import urllib.request

EPISODE = None  # filled in by the workflow
ONLY_LINES = ""  # filled in by the workflow
ONLY_SHOTS = ""  # filled in by the workflow
REPO_RAW = "https://raw.githubusercontent.com/niktailnest-collab/the-money-machine/main"
ANIME = ("anime film still, cel shaded characters, highly detailed painted background, cinematic lighting, "
         "soft colours, beautiful anime illustration")
NEG = ("bad anatomy, extra arms, extra hands, extra fingers, missing fingers, deformed hands, mutated, "
       "disfigured face, two heads, duplicate person, crowd, blurry, lowres, text, watermark, logo, signature, "
       "realistic photo, 3d render")


def storyboard():
    with urllib.request.urlopen(f"{REPO_RAW}/episodes/{EPISODE}/storyboard.json") as r:
        sb = json.loads(r.read().decode("utf-8"))
    shots = {}
    for sid, s in sb["shots"].items():
        pr = s["prompt"]
        for cid, c in sb["chars"].items():
            pr = pr.replace("{" + cid + "}", c.get("desc", cid))
        shots[sid] = (pr, s.get("who"))
    lines = [(l["id"], l["spk"], l["text"], l.get("sub"), l["ex"], l["cfg"]) for l in sb["lines"]]
    voices = {cid: c["voice"] for cid, c in sb["chars"].items()}
    chars = tuple(cid for cid, c in sb["chars"].items() if c.get("face"))
    if ONLY_SHOTS:  # "none" = voices only
        shots = {k: v for k, v in shots.items() if k in ONLY_SHOTS.split(",")}
    if ONLY_LINES:
        lines = [l for l in lines if l[0] in ONLY_LINES.split(",")]
    return sb, shots, lines, voices, chars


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


def pick_on_gpu(W, OUT):
    """Judge every painted take right here with the GPU's own vision AI (studio/local_vl.py): no outside quota.
    Writes OUT/kaggle_pick.json + kaggle_pick_report.md for the pick workflow."""
    import os
    import subprocess

    def sh(cmd):
        subprocess.run(cmd, shell=True)
    sh("pip install -q -U bitsandbytes accelerate 'transformers>=4.57' mediapipe")
    sh(f"rm -rf {W}/repo && git clone -q --depth 1 https://github.com/niktailnest-collab/the-money-machine {W}/repo")
    face = f"{W}/face.task"
    sh(f"curl -sSL -o {face} https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/"
       "float16/1/face_landmarker.task")
    env = dict(os.environ, LOCAL_VL="1", PYTHONPATH=f"{W}/repo")
    r = subprocess.run(f"cd {W}/repo && python studio/picker.py {EPISODE} {OUT}/shots {face}", shell=True, env=env)
    ep = f"{W}/repo/episodes/{EPISODE}"
    if r.returncode == 0 and os.path.exists(f"{ep}/pick.json"):
        sh(f"cp {ep}/pick.json {OUT}/kaggle_pick.json && cp {ep}/pick_report.md {OUT}/kaggle_pick_report.md")
    sh(f"rm -rf {W}/repo")


def main():
    sb, NEW_SHOTS, LINES, VOICE_REF, CHARS = storyboard()
    import gc
    import subprocess
    import time

    os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
    W = "/kaggle/working"
    OUT = f"{W}/out"
    os.makedirs(f"{OUT}/voice", exist_ok=True)
    os.makedirs(f"{OUT}/shots", exist_ok=True)
    stats = {}
    t0 = time.time()

    def log(k, v):
        stats[k] = v
        print(k, v, flush=True)
        json.dump(stats, open(f"{OUT}/stats.json", "w"), indent=1)

    def sh(cmd):
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        if r.returncode:
            print(r.stdout[-2000:], r.stderr[-3000:], flush=True)
        return r.returncode == 0

    # approved voices and faces from the repo
    for spk, f in VOICE_REF.items():
        sh(f"wget -q -O {W}/ref_{spk}.wav {REPO_RAW}/voice_bank/{f}")
    for c in CHARS:
        sh(f"wget -q -O {W}/face_{c}.png {REPO_RAW}/char_bank/{c}.png")

    # ---------------- voices on GPU 1 (background)
    t = time.time()
    ok = sh(f"pip install -q uv && uv venv {W}/cbenv --python 3.11 && "
            f"uv pip install --python {W}/cbenv/bin/python chatterbox-tts soundfile 'setuptools<81'")
    log("voice_install", [ok, round(time.time() - t, 1)])
    open(f"{W}/cb_run.py", "w").write(CB_SCRIPT)
    jobs = [{"name": lid, "text": text, "ex": ex, "cfg": cfg, "ref": f"{W}/ref_{spk}.wav"}
            for lid, spk, text, _s, ex, cfg in LINES]
    json.dump(jobs, open(f"{W}/cb_jobs.json", "w"))
    import torch
    ngpu = torch.cuda.device_count()
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONSTARTUP")}
    env["PYTHONNOUSERSITE"] = "1"
    env["CUDA_VISIBLE_DEVICES"] = "1" if ngpu > 1 else "0"
    vlog = open(f"{OUT}/voice/voice.log", "w")
    vp = subprocess.Popen(f"{W}/cbenv/bin/python -s {W}/cb_run.py {OUT}/voice {W}/cb_jobs.json", shell=True,
                          stdout=vlog, stderr=subprocess.STDOUT, env=env) if ok else None
    tv = time.time()
    if ngpu < 2 and vp is not None:
        vp.wait()

    # ---------------- paintings on GPU 0 (skipped when only voices are redone)
    if NEW_SHOTS:
        sh("pip install -q -U diffusers transformers accelerate safetensors")
        from diffusers import DPMSolverMultistepScheduler, StableDiffusionXLPipeline
        from PIL import Image
        from transformers import CLIPVisionModelWithProjection
        dev = "cuda:0"
        t = time.time()
        enc = CLIPVisionModelWithProjection.from_pretrained("h94/IP-Adapter", subfolder="models/image_encoder",
                                                            torch_dtype=torch.float16)
        pipe = StableDiffusionXLPipeline.from_pretrained("stabilityai/stable-diffusion-xl-base-1.0", image_encoder=enc,
                                                         torch_dtype=torch.float16, variant="fp16").to(dev)
        pipe.scheduler = DPMSolverMultistepScheduler.from_config(pipe.scheduler.config, use_karras_sigmas=True)
        pipe.set_progress_bar_config(disable=True)
        pipe.load_ip_adapter("h94/IP-Adapter", subfolder="sdxl_models",
                             weight_name="ip-adapter-plus-face_sdxl_vit-h.safetensors")
        faces = {c: Image.open(f"{W}/face_{c}.png").convert("RGB") for c in CHARS}
        blank = Image.new("RGB", (224, 224), (128, 128, 128))
        for i, (sid, (pr, who)) in enumerate(NEW_SHOTS.items()):
            pipe.set_ip_adapter_scale(0.45 if who else 0.0)
            for k in range(4):
                pipe(f"{ANIME}, {pr}" + (", single person, solo" if who else ""), negative_prompt=NEG,
                     ip_adapter_image=faces[who] if who else blank, width=1344, height=768, num_inference_steps=30,
                     guidance_scale=6.0, generator=torch.Generator(dev).manual_seed(sb.get("seed", 3100) + 37 * i + k)
                     ).images[0].save(f"{OUT}/shots/{sid}_{k}.png")
            log(f"paint_{sid}", round(time.time() - t, 1))
        del pipe, enc
        gc.collect()
        torch.cuda.empty_cache()
        from transformers import pipeline as hf_pipeline
        depth = hf_pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf", device=0)
        for f in sorted(os.listdir(f"{OUT}/shots")):
            if f.endswith(".png") and "_depth" not in f:
                depth(Image.open(f"{OUT}/shots/{f}"))["depth"].save(f"{OUT}/shots/{f[:-4]}_depth.png")

    if vp is not None:
        try:
            vp.wait(timeout=max(600, 10.5 * 3600 - (time.time() - t0)))
        except subprocess.TimeoutExpired:
            vp.kill()
        log("voices_rc", vp.returncode)
        log("voices_s", round(time.time() - tv, 1))
    vlog.close()
    print(open(f"{OUT}/voice/voice.log").read()[-4000:], flush=True)
    if os.listdir(f"{OUT}/shots"):
        tp = time.time()
        try:
            pick_on_gpu(W, OUT)
        except Exception as e:  # the GitHub picker (online AIs) is the backup
            print("GPU picker failed:", type(e).__name__, e, flush=True)
        log("pick_s", round(time.time() - tp, 1))
    log("total_s", round(time.time() - t0, 1))
    sh(f"rm -rf {W}/cbenv /root/.cache/uv {W}/*.py {W}/*.json {W}/*.wav {W}/*.png")


if __name__ == "__main__":
    main()
