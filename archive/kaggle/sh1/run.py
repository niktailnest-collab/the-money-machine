"""Money & Machines Shorts batch 1. Runs ON Kaggle's free GPUs.

Short A (trailer for One Laptop v3): two narrator lines (hook and ending); pictures come from the long video.
Short B (AI tool: Zapier Next Gen Zaps), hosted by Sanne: vertical paintings + her lines.
Voices from voice_bank/, faces from char_bank/ in the repo. Data is imported by story_test/shorts.py.
"""
import json
import os

REPO_RAW = "https://raw.githubusercontent.com/niktailnest-collab/the-money-machine/main"
ANIME = ("anime film still, cel shaded characters, highly detailed painted background, cinematic lighting, "
         "soft colours, beautiful anime illustration")
NEG = ("bad anatomy, extra arms, extra hands, extra fingers, missing fingers, deformed hands, mutated, "
       "disfigured face, two heads, duplicate person, crowd, blurry, lowres, text, watermark, logo, signature, "
       "realistic photo, 3d render")
S = "a young woman with a short black bob haircut and round glasses in a mustard yellow hoodie"

SHOTS = {  # vertical 768x1344
    "z1": (f"close-up of {S} grinning excitedly at the viewer, cozy home office with plants and warm lamp light, "
           "head and shoulders", "sanne"),
    "z2": (f"{S} sitting at a desk chatting with an AI on her laptop at night, side view, waist up, screen glow",
           "sanne"),
    "z3": ("a small cozy shop counter with a laptop, a card payment terminal and a coffee cup, warm morning light, "
           "no people", None),
    "z4": ("a closed laptop on a desk at night next to a window with city lights, soft glowing light, peaceful, "
           "no people", None),
    "z5": (f"close-up of {S} with a thoughtful raised eyebrow, looking at the viewer, cozy home office, head and "
           "shoulders", "sanne"),
}

# id, speaker, spoken text, subtitle (None = same), exaggeration, cfg_weight
LINES = [
    ("A01", "narr", "He went from five hundred dollars a month... to an AI app making six figures. Alone.",
     "He went from $500 a month... to an AI app making six figures. Alone.", 0.85, 0.3),
    ("A02", "narr", "The full story, step by step, is on our channel.", None, 0.8, 0.3),
    ("B01", "sanne", "Zapier just let AI build your business automations for you. And yes, there's a free plan.",
     None, 0.9, 0.3),
    ("B02", "sanne", "It's called Next Gen Zaps. It came out in open beta on December first.", None, 0.75, 0.35),
    ("B03", "sanne", "Here's how it works. You open Claude, ChatGPT or Cursor, and just describe the job.",
     None, 0.75, 0.35),
    ("B04", "sanne", "Like: when someone pays me, add them to my spreadsheet, and send a thank-you email.",
     None, 0.7, 0.35),
    ("B05", "sanne", "The AI builds it. You check it and approve it. Nothing goes live until you say yes.",
     None, 0.75, 0.35),
    ("B06", "sanne", "Then Zapier keeps it running, even after you close your laptop. It connects to over ten "
     "thousand apps.", "Then Zapier keeps it running, even after you close your laptop. It connects to 10,000+ apps.",
     0.8, 0.3),
    ("B07", "sanne", "And if a run breaks, Zapier finds the problem and suggests a fix. You decide which fixes it "
     "can apply on its own.", None, 0.7, 0.35),
    ("B08", "sanne", "The catch? Building it is free, but every run uses tasks. The free plan gives you a hundred a "
     "month, with limits. Paid plans start around twenty dollars.", "The catch? Building it is free, but every run "
     "uses tasks. The free plan gives you 100 a month, with limits. Paid plans start around $20.", 0.65, 0.4),
    ("B09", "sanne", "It's still a beta, so expect a few rough edges.", None, 0.6, 0.4),
    ("B10", "sanne", "Want the story of a guy who built a six-figure AI app on his own? It's on our channel.",
     None, 0.85, 0.3),
]
VOICE_REF = {"narr": "narrator_young_male_energetic.wav", "pieter": "man_late20s_warm.wav",
             "sanne": "woman_late20s_teasing.wav"}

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
    for c in ("pieter", "sanne"):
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

    # ---------------- new paintings on GPU 0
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
    faces = {c: Image.open(f"{W}/face_{c}.png").convert("RGB") for c in ("pieter", "sanne")}
    blank = Image.new("RGB", (224, 224), (128, 128, 128))
    for i, (sid, (pr, who)) in enumerate(SHOTS.items()):
        pipe.set_ip_adapter_scale(0.45 if who else 0.0)
        for k in range(4):
            pipe(f"{ANIME}, {pr}" + (", single person, solo" if who else ""), negative_prompt=NEG,
                 ip_adapter_image=faces[who] if who else blank, width=768, height=1344, num_inference_steps=30,
                 guidance_scale=6.0, generator=torch.Generator(dev).manual_seed(1300 + 37 * i + k)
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
    log("total_s", round(time.time() - t0, 1))
    sh(f"rm -rf {W}/cbenv /root/.cache/uv {W}/*.py {W}/*.json {W}/*.wav {W}/*.png")


if __name__ == "__main__":
    main()
