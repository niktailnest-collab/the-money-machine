"""Money & Machines - "One Laptop" v3 (chaptered). Runs ON Kaggle's free GPUs.

Reuses the approved paintings of v2 (release kaggle-ol2-16) and the approved voices (voice_bank/) and faces
(char_bank/) from the repo. This job only paints the new scenes (4 takes each) and speaks every line.
The data at the top is imported by story_test/ol3.py, which cuts the film.
"""
import json
import os

REPO_RAW = "https://raw.githubusercontent.com/niktailnest-collab/the-money-machine/main"
ANIME = ("anime film still, cel shaded characters, highly detailed painted background, cinematic lighting, "
         "soft colours, beautiful anime illustration")
NEG = ("bad anatomy, extra arms, extra hands, extra fingers, missing fingers, deformed hands, mutated, "
       "disfigured face, two heads, duplicate person, crowd, blurry, lowres, text, watermark, logo, signature, "
       "realistic photo, 3d render")
PT = "a lean teenage boy with short light brown hair in a plain navy t-shirt"
PY = "a lean young man with short light brown hair in a plain navy t-shirt"

NEW_SHOTS = {
    "n1": (f"{PT} wearing big headphones at a desk with a music keyboard and speakers in a small bedroom, rainy "
           "Dutch window, evening, side view, waist up", "pieter"),
    "n2": (f"back view of {PY} with a big backpack walking along a rainy Dutch train station platform, leaving",
           "pieter"),
    "n3": ("a home music studio desk with a keyboard, two speakers and a glowing monitor showing a sound wave, "
           "rainy window, evening, no people", None),
    "n5": (f"close-up of {PY} working late at night, laptop glow on his face, focused, small dark room, head and "
           "shoulders, looking at the viewer", "pieter"),
    "n7": (f"side view of {PY} working on a laptop in a bright coworking space in Southeast Asia with plants and "
           "big windows, waist up", "pieter"),
    "n8": (f"{PY} smiling at a laptop in an open beach hut workspace in Thailand, palm trees, sunny, waist up",
           "pieter"),
    "n10": ("a glowing server room with rows of computer racks and blue lights, cinematic, no people", None),
}

# id, speaker, spoken text, subtitle (None = same), exaggeration, cfg_weight
LINES = [
    ("V01", "narr", "This guy runs an AI app that makes over a hundred thousand dollars a month. His whole team? "
     "Just him.", "This guy runs an AI app that makes over $100,000 a month. His whole team? Just him.", 0.8, 0.35),
    ("V02", "narr", "But this isn't a story about getting lucky. It's a story about how he did it. Step by step.",
     None, 0.7, 0.4),
    ("V03", "narr", "The Netherlands. Pieter grows up making electronic music, drum and bass, and uploads it to "
     "YouTube back when almost nobody did that.", None, 0.6, 0.4),
    ("V04", "pieter", "I was always making stuff. Music, code, whatever. I just liked shipping things.", None, 0.55, 0.45),
    ("V05", "narr", "He finishes a business degree. His YouTube channels pay him around two thousand dollars a month. "
     "So he skips the normal job.", "He finishes a business degree. His YouTube channels pay him around $2,000 a "
     "month. So he skips the normal job.", 0.65, 0.4),
    ("V06", "sanne", "You're still in Asia? Everyone keeps asking when you're coming home to get a real job.",
     None, 0.8, 0.3),
    ("V07", "pieter", "Ha, yeah... soon. I'm working on stuff.", None, 0.55, 0.45),
    ("V08", "sanne", "What stuff, though?", None, 0.75, 0.35),
    ("V09", "pieter", "A tool that shows YouTube creators all their stats in one place. I taught myself to code for "
     "it. Googling everything. Stack Overflow, all night.", None, 0.65, 0.4),
    ("V10", "sanne", "And?", None, 0.7, 0.4),
    ("V11", "pieter", "A whole year. Zero dollars.", None, 0.45, 0.5),
    ("V12", "pieter", "My YouTube money is dropping every month. And everything I start... I never finish. I never "
     "launch.", None, 0.4, 0.5),
    ("V13", "pieter", "Okay. The problem isn't ideas. It's that I never ship. So... I make it impossible not to.",
     None, 0.7, 0.4),
    ("V14", "pieter", "Twelve startups. Twelve months. One every month. In public. ... Publish.",
     "12 startups. 12 months. One every month. In public. ... Publish.", 0.75, 0.35),
    ("V15", "narr", "The rule: build it fast and rough. Launch it. Move on. Most of them will fail. That's the point.",
     None, 0.75, 0.35),
    ("V16", "pieter", "Every city I go to, same question. Is the internet fast? Is it cheap? Is it safe?",
     None, 0.6, 0.4),
    ("V17", "pieter", "Instead of building a website first... I'll just make a spreadsheet.", None, 0.7, 0.4),
    ("V18", "pieter", "And tweet it. Anyone can edit.", None, 0.75, 0.35),
    ("V19", "sanne", "Wait. Strangers are filling in your spreadsheet for you?", None, 0.9, 0.3),
    ("V20", "pieter", "Hundreds of them. That's the test. If people do the work for free, they actually want this.",
     None, 0.75, 0.35),
    ("V21", "narr", "So he turns it into a real website, with the simplest tools possible. Plain HTML, a bit of "
     "jQuery, PHP, and a tiny SQLite database on one cheap server.", None, 0.6, 0.4),
    ("V22", "narr", "He calls it Nomad List. It's project number four.", "He calls it Nomad List. It's project #4.",
     0.7, 0.35),
    ("V23", "pieter", "Number one on Hacker News. And number one on Product Hunt?!",
     "#1 on Hacker News. And #1 on Product Hunt?!", 1.0, 0.25),
    ("V24", "narr", "Then a company offers to sponsor the site for five thousand dollars a month.",
     "Then a company offers to sponsor the site for $5,000 a month.", 0.75, 0.35),
    ("V25", "pieter", "People want to meet each other here. I can't code a login system yet... so I'll just start a "
     "paid Slack group.", None, 0.6, 0.4),
    ("V26", "narr", "No perfect product. Money first, features later. Nomad List finally pays his bills, and then "
     "some.", None, 0.7, 0.35),
    ("V27", "narr", "August twenty twenty-two. Stable Diffusion comes out free, and anyone can make images from text.",
     "August 2022. Stable Diffusion comes out free, and anyone can make images from text.", 0.75, 0.35),
    ("V28", "pieter", "Wait. There's a method called DreamBooth. You give it a few selfies, and it learns your face.",
     None, 0.85, 0.3),
    ("V29", "sanne", "Do you need giant computers for that?", None, 0.75, 0.35),
    ("V30", "pieter", "Nope. I rent them. A site called Replicate runs the AI for me. I just send it the photos.",
     None, 0.65, 0.4),
    ("V31", "narr", "He builds Avatar AI on top of it. And it goes viral.", None, 0.85, 0.3),
    ("V32", "pieter", "A hundred and fifty thousand dollars... in the first week?!", "$150,000... in the first week?!",
     1.0, 0.25),
    ("V33", "narr", "Then a big, funded phone app jumps on the same trend, and shoots to number one.",
     "Then a big, funded phone app jumps on the same trend, and shoots to #1.", 0.55, 0.45),
    ("V34", "pieter", "Honestly? I quickly realized it wasn't my thing, because it was so cheesy.", None, 0.6, 0.4),
    ("V35", "pieter", "What if it's not cartoons? What if it's real photos? No studio. No photographer. Just you, "
     "anywhere.", None, 0.65, 0.4),
    ("V36", "pieter", "Ugh. That's not a face. That's a potato.", None, 0.9, 0.3),
    ("V37", "pieter", "It was so bad... but still people signed up to it.", None, 0.55, 0.45),
    ("V38", "narr", "So he fixes it, night after night. For a while, he even pays an AI developer to help tune the "
     "models. The heavy AI work stays rented, on Replicate.", None, 0.6, 0.4),
    ("V39", "sanne", "Isn't renting all that AI expensive?", None, 0.75, 0.35),
    ("V40", "pieter", "It's not cheap. But people pay for it, so it pays for itself.", None, 0.6, 0.4),
    ("V41", "pieter", "Photo AI... is live.", None, 0.7, 0.4),
    ("V42", "narr", "By August twenty twenty-four, it passes a hundred thousand dollars a month.",
     "By August 2024, it passes $100,000 a month.", 0.85, 0.3),
    ("V43", "sanne", "Okay, okay. So how big is your team now? Fifty people?", None, 0.8, 0.3),
    ("V44", "pieter", "Employees: one. Just me, on my laptop.", "\"Employees: 1 = just me on my laptop\"", 0.6, 0.4),
    ("V45", "narr", "Looking back, here's what he did. He solved a problem he had himself. He tested it with "
     "something free, a spreadsheet. He built with the simplest tools he knew.", None, 0.6, 0.4),
    ("V46", "narr", "He rented the AI instead of building it. He charged from day one. And he shared everything in "
     "public.", None, 0.65, 0.4),
    ("V47", "pieter", "And I finished things. That's the whole secret.", None, 0.6, 0.4),
    ("V48", "narr", "Who should we follow next? Tell us in the comments.", None, 0.8, 0.3),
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
    for i, (sid, (pr, who)) in enumerate(NEW_SHOTS.items()):
        pipe.set_ip_adapter_scale(0.45 if who else 0.0)
        for k in range(4):
            pipe(f"{ANIME}, {pr}" + (", single person, solo" if who else ""), negative_prompt=NEG,
                 ip_adapter_image=faces[who] if who else blank, width=1344, height=768, num_inference_steps=30,
                 guidance_scale=6.0, generator=torch.Generator(dev).manual_seed(900 + 37 * i + k)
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
