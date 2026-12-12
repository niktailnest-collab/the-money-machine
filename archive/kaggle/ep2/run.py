"""Money & Machines - Episode 2 "The Weekend App" (Tony Dinh / TypingMind). Runs ON Kaggle's free GPUs.

Paints every scene (4 takes each, faces from char_bank/tony.png and char_bank/mai.png) and speaks every line with the
owner-approved voices in voice_bank/. The data at the top is imported by story_test/ep2.py, which cuts the film.
"""
import json
import os

REPO_RAW = "https://raw.githubusercontent.com/niktailnest-collab/the-money-machine/main"
ANIME = ("anime film still, cel shaded characters, highly detailed painted background, cinematic lighting, "
         "soft colours, beautiful anime illustration")
NEG = ("bad anatomy, extra arms, extra hands, extra fingers, missing fingers, deformed hands, mutated, "
       "disfigured face, two heads, duplicate person, crowd, blurry, lowres, text, watermark, logo, signature, "
       "realistic photo, 3d render")
TY = "a slim young Vietnamese man with messy black hair and black rectangular glasses in a plain grey t-shirt"
MY = ("a young Vietnamese woman with long dark hair in a side braid, wearing a tan baseball cap and an olive green "
      "overshirt")

NEW_SHOTS = {
    "o1": (f"{TY} smiling at a laptop at night beside a big window with city lights, side view, waist up", "tony"),
    "s1": ("view from a high-rise apartment window over the Singapore skyline at dusk, empty quiet streets, no people",
           None),
    "s2": (f"{TY} working on a laptop at a small desk in a tiny apartment at night, side view, waist up", "tony"),
    "s3": (f"close-up of {TY} looking tired, laptop glow on his face, late night, head and shoulders", "tony"),
    "s4": ("a closed laptop on a desk beside a cold cup of coffee, dim room at night, no people", None),
    "d1": ("a laptop on a wooden desk, its screen showing small colourful abstract app windows, morning light, "
           "no people", None),
    "d2": (f"{TY} smiling in surprise at his laptop, morning light, head and shoulders", "tony"),
    "t1": (f"{TY} sitting by a window looking pleased, evening city lights outside, waist up", "tony"),
    "t2": (f"back view of {TY} with a backpack walking out of a glass office building at sunset, leaving", "tony"),
    "t3": (f"{TY} on a video call at home, looking at the viewer, friendly, warm lamp light, head and shoulders",
           "tony"),
    "k1": (f"{TY} working on a laptop at a rooftop cafe in Ho Chi Minh City, sunny, plants, waist up", "tony"),
    "k2": (f"close-up of {TY} wide-eyed in shock looking at the viewer, laptop glow, evening, head and shoulders",
           "tony"),
    "x1": ("a dark city at night in heavy rain, wet streets reflecting neon lights, no people", None),
    "x2": (f"{TY} sitting alone in a dark room looking down, sad, rain on the window, laptop glow, head and "
           "shoulders", "tony"),
    "x3": ("an empty office chair in front of a dark desk at night, rain on the window, no people", None),
    "w1": ("sunrise over Ho Chi Minh City rooftops, warm golden light, birds, no people", None),
    "w2": (f"close-up of {TY} wearing headphones, focused, coding at night, monitor glow on his face, head and "
           "shoulders", "tony"),
    "w3": ("a messy desk at night with a laptop, coffee cups and blank sticky notes, glowing screen, no people", None),
    "l1": (f"{TY} grinning widely at his laptop, bright morning light, head and shoulders", "tony"),
    "l2": ("a smartphone lying on a wooden desk, its blank screen glowing softly, morning light, no people", None),
    "g1": ("a modern glass meeting room with a big blank screen and empty chairs, city view, no people", None),
    "g2": (f"{TY} looking exhausted, leaning back in a chair, evening light, head and shoulders", "tony"),
    "g3": (f"{TY} relaxed with a laptop at a beach cafe in Da Nang, palm trees, sea, sunny, waist up", "tony"),
    "e1": (f"back view of {TY} walking on a beach at sunset carrying a surfboard, calm sea", "tony"),
    "m1": (f"{MY} on a video call at home, looking at the viewer, cheerful, bright apartment with plants, head and "
           "shoulders", "mai"),
    "m2": (f"{MY} at a cafe looking at the viewer, surprised, warm light, head and shoulders", "mai"),
    "m3": (f"{MY} at home in the evening looking at the viewer, concerned, soft lamp light, head and shoulders",
           "mai"),
}

# id, speaker, spoken text, subtitle (None = same), exaggeration, cfg_weight
LINES = [
    ("E01", "narr", "This guy built an AI app in one weekend. In its first week, it made twenty-two thousand dollars.",
     "This guy built an AI app in one weekend. In its first week, it made $22,000.", 0.8, 0.35),
    ("E02", "mai", "One weekend? You're joking.", None, 0.8, 0.3),
    ("E03", "narr", "But a few weeks earlier, he'd lost the business he spent two years building. Overnight. Because "
     "of a price change he couldn't control.", None, 0.7, 0.4),
    ("E04", "narr", "Singapore, twenty twenty. Lockdown. Tony Dinh, a senior software engineer at Zendesk, works from a "
     "tiny apartment, far from home in Vietnam.", "Singapore, 2020. Lockdown. Tony Dinh, a senior software engineer at "
     "Zendesk, works from a tiny apartment, far from home in Vietnam.", 0.55, 0.4),
    ("E05", "narr", "At night, he builds his own app. A tool for reading log files on a Mac. He wants it perfect.",
     None, 0.55, 0.4),
    ("E06", "tony", "Six months. Ninety-five percent test coverage. And not a single user.",
     "Six months. 95% test coverage. And not a single user.", 0.5, 0.4),
    ("E07", "narr", "He gets bored. He quits the project.", None, 0.5, 0.4),
    ("E08", "mai", "So what happened to the perfect app?", "So what happened to the \"perfect app\"?", 0.75, 0.35),
    ("E09", "tony", "It's perfect. And it's in a folder nobody will ever open.", None, 0.55, 0.4),
    ("E10", "narr", "So he tries the opposite. Something small, in two weeks. Dev Utils: a box of little offline tools "
     "developers use every day.", "So he tries the opposite. Something small, in two weeks. DevUtils: a box of little "
     "offline tools developers use every day.", 0.6, 0.4),
    ("E11", "tony", "Friends use it every day. Okay. Nine dollars, one time. Let's see.",
     "Friends use it every day. Okay. $9, one time. Let's see.", 0.6, 0.4),
    ("E12", "narr", "He posts it on Hacker News. Strangers buy it.", None, 0.7, 0.35),
    ("E13", "tony", "That was my first dollar earned through the internet!",
     "\"That was my first dollar earned through the internet!\"", 0.8, 0.3),
    ("E14", "narr", "He wants more people to see his work. But on Twitter, he has about a hundred followers.",
     "He wants more people to see his work. But on Twitter, he has about 100 followers.", 0.55, 0.4),
    ("E15", "narr", "So he builds a toy: a progress bar around his profile picture, counting up to a thousand followers. "
     "People love it. He calls it Black Magic, and adds a Pro version for four dollars a month.",
     "So he builds a toy: a progress bar around his profile picture, counting up to 1,000 followers. People love it. "
     "He calls it Black Magic, and adds a Pro version for $4 a month.", 0.65, 0.4),
    ("E16", "narr", "September twentieth, twenty twenty-one. He quits his job.",
     "September 20, 2021. He quits his job.", 0.7, 0.35),
    ("E17", "mai", "You left Zendesk? For a Twitter tool?", None, 0.85, 0.3),
    ("E18", "tony", "I saved enough for two years. Goal: a thousand dollars a month, within one year.",
     "I saved enough for two years. Goal: $1,000 a month, within one year.", 0.55, 0.4),
    ("E19", "mai", "And if it doesn't work?", None, 0.7, 0.35),
    ("E20", "tony", "Then I go back to Vietnam. It's cheaper. I'd have four years.", None, 0.55, 0.4),
    ("E21", "narr", "It works. By February twenty twenty-two, Black Magic makes four thousand dollars a month, and Tony "
     "has twenty-eight thousand followers.", "It works. By February 2022, Black Magic makes $4,000 a month, and Tony "
     "has 28,000 followers.", 0.75, 0.35),
    ("E22", "narr", "By early twenty twenty-three: about fourteen thousand a month.",
     "By early 2023: about $14,000 a month.", 0.7, 0.35),
    ("E23", "tony", "Someone just offered five hundred thousand dollars for Black Magic.",
     "Someone just offered $500,000 for Black Magic.", 0.7, 0.35),
    ("E24", "mai", "Half a million?! Take it!", None, 0.85, 0.3),
    ("E25", "tony", "No. It's growing. I'm keeping it.", None, 0.6, 0.4),
    ("E26", "narr", "Then Elon Musk buys Twitter. And Twitter's data, which Black Magic runs on, stops being free.",
     None, 0.65, 0.4),
    ("E27", "narr", "The new price: forty-two thousand dollars a month. Black Magic makes fourteen.",
     "The new price: $42,000 a month. Black Magic makes $14,000.", 0.7, 0.35),
    ("E28", "tony", "Three times more than the whole business earns.", None, 0.5, 0.4),
    ("E29", "tony", "I would have totally paid five thousand a month, if this had been announced one month earlier.",
     "\"I would have totally paid $5K/month if this had been announced one month earlier.\"", 0.6, 0.4),
    ("E30", "narr", "He has no choice. He sells Black Magic to Hypefury for a hundred and twenty-eight thousand "
     "dollars. Three months after saying no to five hundred.", "He has no choice. He sells Black Magic to Hypefury "
     "for $128,000. Three months after saying no to $500,000.", 0.6, 0.4),
    ("E31", "mai", "Are you okay?", None, 0.6, 0.4),
    ("E32", "tony", "I built my whole business on someone else's platform. Never again.", None, 0.6, 0.4),
    ("E33", "narr", "March first, twenty twenty-three. OpenAI opens ChatGPT to developers.",
     "March 1, 2023. OpenAI opens ChatGPT to developers.", 0.75, 0.35),
    ("E34", "narr", "Tony has tried AI before. Two little AI apps. Together, they made about a hundred dollars.",
     "Tony has tried AI before. Two little AI apps. Together, they made about $100.", 0.55, 0.4),
    ("E35", "tony", "But I use ChatGPT all day. And the website drives me crazy.", None, 0.65, 0.35),
    ("E36", "narr", "March second. He asks ChatGPT to name his new app. It suggests: Typing Mind. He buys the domain "
     "the same day.", "March 2. He asks ChatGPT to name his new app. It suggests: TypingMind. He buys the domain the "
     "same day.", 0.65, 0.4),
    ("E37", "narr", "The first few days go slowly. He's distracted. So he gives it the whole weekend.", None, 0.6, 0.4),
    ("E38", "mai", "So what's different about yours?", None, 0.7, 0.35),
    ("E39", "tony", "Everything that annoys me on the ChatGPT website, fixed. And there's no server. You paste in your "
     "own OpenAI key, and it stays on your computer.", None, 0.6, 0.4),
    ("E40", "mai", "No server? Then what does it cost you to run?", None, 0.75, 0.35),
    ("E41", "tony", "Almost nothing. So I can sell it once. Pay one time, keep it forever.", None, 0.6, 0.4),
    ("E42", "narr", "Monday. Five days after OpenAI's news, he posts it on Twitter. People want it. He adds a payment "
     "button.", None, 0.7, 0.35),
    ("E43", "tony", "First sale.", None, 0.8, 0.3),
    ("E44", "narr", "Every new feature gets its own tweet. A thousand dollars in one day. Two thousand the next. Then "
     "four.", "Every new feature gets its own tweet. $1,000 in one day. $2,000 the next. Then $4,000.", 0.8, 0.3),
    ("E45", "narr", "By March tenth: ten thousand dollars. March eleventh, he launches on Product Hunt.",
     "By March 10: $10,000. March 11, he launches on Product Hunt.", 0.8, 0.3),
    ("E46", "tony", "Number one product of the day?!", "#1 Product of the Day?!", 0.9, 0.3),
    ("E47", "narr", "In one day, sales go from ten thousand to twenty-two thousand dollars.",
     "In one day, sales go from $10,000 to $22,000.", 0.85, 0.3),
    ("E48", "mai", "Twenty-two thousand?! For a weekend app?", "$22,000?! For a weekend app?", 0.9, 0.3),
    ("E49", "tony", "For two years of followers. And one weekend.", None, 0.6, 0.4),
    ("E50", "narr", "Then companies start asking for it. So he builds a Team version, for whole offices.", None, 0.6,
     0.4),
    ("E51", "narr", "Big companies want proof it's safe. He spends more than twenty thousand dollars on security "
     "checks: SOC two, HIPAA and GDPR.", "Big companies want proof it's safe. He spends more than $20,000 on security "
     "checks: SOC 2, HIPAA and GDPR.", 0.55, 0.4),
    ("E52", "narr", "He sells his screenshot app, Xnapper, for a hundred and fifty thousand dollars, to give Typing Mind "
     "all his time.", "He sells his screenshot app, Xnapper, for $150,000, to give TypingMind all his time.", 0.6, 0.4),
    ("E53", "tony", "Sales calls all day. My throat hurts. My head is spinning.", None, 0.55, 0.4),
    ("E54", "narr", "One company signs up three thousand people at once.",
     "One company signs up 3,000 people at once.", 0.75, 0.35),
    ("E55", "narr", "November twenty twenty-four. Twenty months after that weekend, Typing Mind passes one million "
     "dollars in a single year.", "November 2024. Twenty months after that weekend, TypingMind passes $1 million in a "
     "single year.", 0.8, 0.3),
    ("E56", "tony", "The biggest and most successful product I've ever built.",
     "\"The biggest and most successful product I've ever built.\"", 0.65, 0.35),
    ("E57", "narr", "Looking back, it took more than a weekend. Two years of posting his work in public. One business "
     "lost to someone else's platform.", None, 0.55, 0.4),
    ("E58", "narr", "So the next one cost almost nothing to run. He charged once, from day one. And he told everyone, "
     "one feature at a time.", None, 0.6, 0.4),
    ("E59", "narr", "Today he works about four hours a day.", None, 0.6, 0.4),
    ("E60", "mai", "Four hours? That's it?", None, 0.85, 0.3),
    ("E61", "tony", "Decouple your input from your output.", "\"Decouple your input from your output.\"", 0.55, 0.4),
    ("E62", "narr", "Who should we follow next? Tell us in the comments.", None, 0.8, 0.3),
]
VOICE_REF = {"narr": "narrator_young_male_energetic.wav", "tony": "man_late20s_calm.wav",
             "mai": "woman_late20s_direct.wav"}
CHARS = ("tony", "mai")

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
    faces = {c: Image.open(f"{W}/face_{c}.png").convert("RGB") for c in CHARS}
    blank = Image.new("RGB", (224, 224), (128, 128, 128))
    for i, (sid, (pr, who)) in enumerate(NEW_SHOTS.items()):
        pipe.set_ip_adapter_scale(0.45 if who else 0.0)
        for k in range(4):
            pipe(f"{ANIME}, {pr}" + (", single person, solo" if who else ""), negative_prompt=NEG,
                 ip_adapter_image=faces[who] if who else blank, width=1344, height=768, num_inference_steps=30,
                 guidance_scale=6.0, generator=torch.Generator(dev).manual_seed(3100 + 37 * i + k)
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
