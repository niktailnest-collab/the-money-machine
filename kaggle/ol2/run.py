"""Money & Machines - "One Laptop" v2 (character-driven). Runs ON Kaggle's free GPUs (2x T4).

Changes from v1 (owner feedback): the characters speak (calls, thoughts), very little narration;
no AI animation of people (stills + camera moves only); age-fitting, casual voices instead of stock ones.

GPU 0: SDXL base 1.0 (30 steps, negative prompt) + IP-Adapter face refs, 4 paintings per shot, depth maps.
GPU 1: voice casting with Dia 1.6B (Apache-2.0): several random casual voices per character, picked by pitch,
       then Chatterbox (MIT) speaks every line in that voice with per-line emotion; Whisper (MIT) checks words.
The data at the top is imported by story_test/ol2.py, which cuts the film.
"""
import json
import os

ANIME = ("anime film still, cel shaded characters, highly detailed painted background, cinematic lighting, "
         "soft colours, beautiful anime illustration")
NEG = ("bad anatomy, extra arms, extra hands, extra fingers, missing fingers, deformed hands, mutated, "
       "disfigured face, two heads, duplicate person, crowd, blurry, lowres, text, watermark, logo, signature, "
       "realistic photo, 3d render")
PY = "a lean young man with short light brown hair in a plain navy t-shirt"
P = "a lean man with short light brown hair and light stubble in a plain navy t-shirt"
S = "a young woman with a short black bob haircut and round glasses in a mustard yellow hoodie"
CHAR_REF = {
    "pieter": f"{ANIME}, close-up portrait of {P}, front view, friendly relaxed face, simple light background",
    "sanne": f"{ANIME}, close-up portrait of {S}, front view, cheerful face, simple light background",
}

# shot id: (prompt, character ref or None)
SHOTS = {
    "o1": (f"close-up of {P} smiling at a laptop at a beach cafe at golden hour, ocean behind, head and shoulders",
           "pieter"),
    "o2": ("empty wooden table with a closed laptop at a beach cafe at sunset, palm trees and ocean, no people", None),
    "a1": ("view of a rainy Asian city at night through a small apartment window, neon reflections, a desk lamp "
           "in the foreground, no people", None),
    "a2": (f"close-up of {PY} on a video call, awkward forced smile, small dim room at night, rain on the window "
           "behind him, head and shoulders, looking at the viewer", "pieter"),
    "a3": (f"close-up of {S} on a video call, teasing grin, bright office with big windows behind her, daytime, "
           "head and shoulders, looking at the viewer", "sanne"),
    "a4": (f"{PY} sitting alone on the edge of a bed in a small dark room at night, looking down, blue light from "
           "a rainy window, side view", "pieter"),
    "a5": (f"close-up of {PY}, eyes wide with a sudden idea, determined, laptop light on his face, dark room, "
           "head and shoulders", "pieter"),
    "a6": ("close-up of a laptop screen glowing in a dark room, a big glowing button on the screen, cinematic, "
           "no people", None),
    "m1": ("a small desk with a laptop, sticky notes and an empty noodle cup in a hostel room, morning light, "
           "no people", None),
    "m2": (f"back view of {PY} with a backpack walking through a busy Asian street market in daylight", "pieter"),
    "m3": (f"close-up of {PY} at a cafe staring at his laptop in total shock, mouth open, bright tropical cafe, "
           "head and shoulders", "pieter"),
    "m4": ("rooftop view over a tropical city at sunset with warm golden light, no people", None),
    "b1": ("a dark room filled with floating glowing portraits and paintings, magical light particles, a laptop "
           "glowing in the center, no people", None),
    "b2": (f"close-up of {P} grinning with excitement at a glowing laptop at night in a hotel room, head and "
           "shoulders", "pieter"),
    "b3": ("close-up of a smartphone lying on a desk at night with its screen glowing brightly, light rays, no "
           "people", None),
    "b4": (f"close-up of {P} laughing in disbelief, hotel room at night, colourful city lights behind the window, "
           "head and shoulders", "pieter"),
    "b5": (f"close-up of {S} on a video call, worried expression, cozy kitchen in the morning behind her, head and "
           "shoulders, looking at the viewer", "sanne"),
    "b6": (f"close-up of {P} on a video call, tired honest half smile, hotel room in the morning, head and "
           "shoulders, looking at the viewer", "pieter"),
    "b7": (f"{P} standing at a big window looking out at a city at dawn, thoughtful, side view, waist up",
           "pieter"),
    "c2": (f"close-up of {P} wincing and laughing at his laptop late at night, messy hair, cold blue light, head "
           "and shoulders", "pieter"),
    "c3": ("dawn light through window blinds onto a desk with many empty coffee cups and a glowing laptop, no "
           "people", None),
    "c4": (f"close-up of {P} with a determined look, late night, laptop light on his face, head and shoulders",
           "pieter"),
    "d1": (f"{P} at a laptop by a hotel window, snow falling outside at night, warm lamp, cozy, waist up, side view",
           "pieter"),
    "d2": (f"{P} sitting at an outdoor cafe table under blooming cherry trees in spring daylight, petals in the "
           "air, relaxed smile, waist up", "pieter"),
    "d3": (f"close-up of {P} on a video call, proud relaxed grin, beach cafe at golden hour behind him, head and "
           "shoulders, looking at the viewer", "pieter"),
    "d4": (f"close-up of {S} on a video call, laughing, city balcony at sunset behind her, head and shoulders, "
           "looking at the viewer", "sanne"),
    "e1": (f"wide shot of a beach at sunset, {P} small in the distance walking along the shore with a backpack, "
           "back view", "pieter"),
    "e2": ("a closed laptop on the sand at sunset, gentle waves, warm glow, no people", None),
}

# id, speaker, spoken text, subtitle (None = same), exaggeration, cfg_weight
# speakers: narr (young, energetic), pieter (late 20s-30s, warm, self-mocking), sanne (his friend, late 20s, teasing)
LINES = [
    ("L01", "narr", "This guy runs an AI app that makes over a hundred thousand dollars a month.",
     "This guy runs an AI app that makes over $100,000 a month.", 0.75, 0.35),
    ("L02", "narr", "And his whole team? It's just him.", None, 0.85, 0.3),
    ("L03", "pieter", "Ten years ago, this laptop made me about five hundred bucks a month. On a good month.",
     "Ten years ago, this laptop made me about $500 a month. On a good month.", 0.6, 0.4),
    ("L04", "sanne", "Pieter! You're still in Asia? Everyone keeps asking when you're coming home to get a real job.",
     None, 0.8, 0.3),
    ("L05", "pieter", "Ha, yeah... soon. I'm, uh... working on stuff.", None, 0.55, 0.45),
    ("L06", "sanne", "You've been working on stuff for a year, man.", None, 0.7, 0.35),
    ("L07", "pieter", "She's not wrong. My music money drops every month. And every project I start... I never finish.",
     None, 0.4, 0.5),
    ("L08", "pieter", "Okay. What if I make it impossible to quit?", None, 0.75, 0.35),
    ("L09", "pieter", "Twelve startups, in twelve months. In public. ... Publish.",
     "12 startups, in 12 months. In public. ... Publish.", 0.7, 0.4),
    ("L10", "pieter", "Month one, shipped. Nobody cares. Month two, shipped. Nobody cares. Month three...",
     None, 0.6, 0.35),
    ("L11", "pieter", "Wait. Number one on Product Hunt? People actually want this?!",
     "Wait. #1 on Product Hunt? People actually want this?!", 1.0, 0.25),
    ("L12", "narr", "That little list of cities for remote workers became Nomad List. And for the first time, his "
     "work was paying him.", None, 0.65, 0.4),
    ("L13", "narr", "Fast forward to twenty twenty-two. AI can suddenly make pictures out of thin air.",
     "Fast forward to 2022. AI can suddenly make pictures out of thin air.", 0.75, 0.35),
    ("L14", "pieter", "Wait... you can train this thing on your own face? Oh, people are gonna love this.",
     None, 0.85, 0.3),
    ("L15", "pieter", "A hundred and fifty thousand dollars... in one week?! That's the most money I've ever made!",
     "$150,000... in one week?! That's the most money I've ever made!", 1.0, 0.25),
    ("L16", "sanne", "Pieter, have you seen the App Store? Some big funded app is doing the exact same thing. It's "
     "number one.", "Pieter, have you seen the App Store? Some big funded app is doing the exact same thing. It's #1.",
     0.65, 0.4),
    ("L17", "pieter", "Yeah... honestly? I quickly realized it wasn't my thing, because it was so cheesy.",
     None, 0.6, 0.4),
    ("L18", "pieter", "But what if it looked like a real photo shoot? No studio. No photographer. Just you, anywhere.",
     None, 0.65, 0.4),
    ("L19", "pieter", "Ugh. That's not a face. That's a potato.", None, 0.9, 0.3),
    ("L20", "pieter", "It was so bad... but still people signed up to it.", None, 0.55, 0.45),
    ("L21", "pieter", "Okay. Then I fix it. Every single night.", None, 0.75, 0.35),
    ("L22", "pieter", "Photo AI... is live.", None, 0.7, 0.4),
    ("L23", "narr", "Week one, about five thousand a month. Then it kept climbing. Past a hundred thousand a month by "
     "August twenty twenty-four.", "Week one: about $5,000 a month. Then it kept climbing. Past $100,000 a month by "
     "August 2024.", 0.85, 0.3),
    ("L24", "sanne", "Okay, okay. So how big is your team now? Fifty people?", None, 0.8, 0.3),
    ("L25", "pieter", "Employees: one. Just me, on my laptop.", "\"Employees: 1 = just me on my laptop\"", 0.6, 0.4),
    ("L26", "sanne", "You're unbelievable.", None, 0.9, 0.3),
    ("L27", "narr", "No investors. No office. Ten years of shipping, and most of it failed first.", None, 0.6, 0.4),
    ("L28", "narr", "AI was the tool. Finishing things was the superpower. Who should we follow next? Tell us in the "
     "comments.", None, 0.75, 0.35),
]

# casting: line each candidate reads, target median pitch range (Hz)
CAST = {
    "narr": ("[S1] Okay, so this guy runs an app that makes six figures a month. And his whole team? It's just him. "
             "Crazy, right?", (115, 150)),
    "pieter": ("[S1] Ha, yeah, I'm, uh, working on something new. Honestly? I think people are gonna love it. "
               "(laughs)", (100, 140)),
    "sanne": ("[S1] Pieter! You're still in Asia? Everyone keeps asking when you're coming home, man!", (175, 235)),
}

ONLY = None  # set to a speaker name for a voices-only rerun of that character
SEEDS = 8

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

    # ---------------- voices on GPU 1 (background): casting with Dia, then lines with Chatterbox
    t = time.time()
    ok = sh(f"pip install -q uv && uv venv {W}/diaenv --python 3.11 && "
            f"uv pip install --python {W}/diaenv/bin/python git+https://github.com/nari-labs/dia.git librosa soundfile "
            f"'setuptools<81' && uv venv {W}/cbenv --python 3.11 && "
            f"uv pip install --python {W}/cbenv/bin/python chatterbox-tts soundfile 'setuptools<81'")
    log("voice_install", [ok, round(time.time() - t, 1)])
    json.dump({k: v for k, v in CAST.items() if ONLY in (None, k)}, open(f"{W}/cast.json", "w"))
    open(f"{W}/cast.py", "w").write(CAST_SCRIPT)
    open(f"{W}/cb_run.py", "w").write(CB_SCRIPT)
    variants = ("", "_b", "_c") if ONLY else ("",)  # voices-only rerun: lines in the top 3 voices, owner picks
    jobs = [{"name": lid + v, "text": text, "ex": ex, "cfg": cfg, "ref": f"{OUT}/voice/ref_{spk}{v}.wav"}
            for v in variants for lid, spk, text, _s, ex, cfg in LINES if ONLY in (None, spk)]
    json.dump(jobs, open(f"{W}/cb_jobs.json", "w"))
    import torch
    ngpu = torch.cuda.device_count()
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONSTARTUP")}
    env["PYTHONNOUSERSITE"] = "1"
    env["CUDA_VISIBLE_DEVICES"] = "1" if ngpu > 1 and not ONLY else "0"
    vlog = open(f"{OUT}/voice/voice.log", "w")
    vcmd = (f"{W}/diaenv/bin/python -s {W}/cast.py {OUT}/voice {W}/cast.json {SEEDS} && "
            f"{W}/cbenv/bin/python -s {W}/cb_run.py {OUT}/voice {W}/cb_jobs.json")
    vp = subprocess.Popen(vcmd, shell=True, stdout=vlog, stderr=subprocess.STDOUT, env=env) if ok else None
    tv = time.time()
    if ONLY:
        vp.wait()
        vlog.close()
        log("voices_rc", vp.returncode)
        log("voices_s", round(time.time() - tv, 1))
        sh(f"rm -rf {W}/diaenv {W}/cbenv /root/.cache/uv {W}/*.py {W}/*.json")
        return

    # ---------------- paintings on GPU 0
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
    refs = {}
    for name, pr in CHAR_REF.items():
        refs[name] = pipe(pr, negative_prompt=NEG, width=1024, height=1024, num_inference_steps=30,
                          guidance_scale=6.0, generator=torch.Generator(dev).manual_seed(11)).images[0]
        refs[name].save(f"{OUT}/shots/ref_{name}.png")
    pipe.load_ip_adapter("h94/IP-Adapter", subfolder="sdxl_models",
                         weight_name="ip-adapter-plus-face_sdxl_vit-h.safetensors")
    blank = Image.new("RGB", (224, 224), (128, 128, 128))
    for i, (sid, (pr, who)) in enumerate(SHOTS.items()):
        pipe.set_ip_adapter_scale(0.45 if who else 0.0)
        for k in range(4):
            pipe(f"{ANIME}, {pr}" + (", single person, solo" if who else ""), negative_prompt=NEG,
                 ip_adapter_image=refs[who] if who else blank, width=1344, height=768, num_inference_steps=30,
                 guidance_scale=6.0, generator=torch.Generator(dev).manual_seed(500 + 37 * i + k)
                 ).images[0].save(f"{OUT}/shots/{sid}_{k}.png")
        log(f"paint_{sid}", round(time.time() - t, 1))
    del pipe, enc
    gc.collect()
    torch.cuda.empty_cache()
    t = time.time()
    from transformers import pipeline as hf_pipeline
    depth = hf_pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf", device=0)
    for f in sorted(os.listdir(f"{OUT}/shots")):
        if f.endswith(".png") and not f.startswith("ref_") and "_depth" not in f:
            depth(Image.open(f"{OUT}/shots/{f}"))["depth"].save(f"{OUT}/shots/{f[:-4]}_depth.png")
    log("depth_s", round(time.time() - t, 1))

    # ---------------- finish voices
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
    # keep only out/ (a working folder with thousands of files makes the download fail)
    sh(f"rm -rf {W}/diaenv {W}/cbenv /root/.cache/uv {W}/*.py {W}/*.json")


if __name__ == "__main__":
    main()
