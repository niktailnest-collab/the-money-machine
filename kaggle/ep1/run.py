"""Money & Machines Ep 1 "One Laptop" - runs ON Kaggle's free GPUs (2x T4).

GPU 1: emotional voices with Chatterbox (MIT). 3 takes per line, Whisper (MIT) checks every take
       and keeps the one whose words match the script best. Narrator in two versions (male, female).
       Voice references are Kokoro voices (Apache-2.0): no real person's voice is copied.
GPU 0: keyframes (SDXL + Lightning + IP-Adapter face for the same character), 2 paintings per shot,
       depth maps (Depth Anything V2 Small), motion clips (LTX-Video 0.9.5), 1-2 takes per shot.

The data at the top (LINES, SHOTS) is also imported by story_test/ep1.py, which cuts the film.
"""
import json
import os

ANIME = ("anime key visual, cel shaded characters, highly detailed painted anime background, dramatic cinematic "
         "lighting, vivid colours, masterpiece anime film still")
PAPER = ("layered paper cut art diorama, handcrafted paper layers with depth and soft shadows, warm light "
         "glowing through paper, intricate papercraft")
P = "a lean man with short light brown hair and light stubble in a plain navy t-shirt"
PY = "a lean young man with short light brown hair in a plain navy t-shirt"
REF = f"{ANIME}, close-up portrait of {P}, front view, friendly relaxed face, simple background"

# id, speaker, spoken text, subtitle text, exaggeration (emotion), cfg_weight (lower = livelier pacing)
LINES = [
    ("n01", "narr", "One guy. One laptop. No employees. No investors.", None, 0.55, 0.45),
    ("n02", "narr", "And an AI app that, by his own public numbers, brings in over a hundred thousand dollars a month.",
     "And an AI app that, by his own public numbers, brings in over $100,000 a month.", 0.8, 0.35),
    ("n03", "narr", "But rewind about ten years... and the same guy was making around five hundred dollars a month.",
     "But rewind about ten years... and the same guy was making around $500 a month.", 0.65, 0.4),
    ("n04", "narr", "Fresh out of university in the Netherlands, his friends got real jobs. He packed a laptop and a "
     "backpack and flew to Asia instead. But his YouTube music money was shrinking.", None, 0.45, 0.5),
    ("n05", "narr", "He has spoken openly about this stretch: falling income, and a depression that made everything "
     "feel stuck.", None, 0.35, 0.5),
    ("n06", "narr", "So he made a strange promise. In public. Twelve startups. Twelve months. One launch every month.",
     None, 0.8, 0.3),
    ("p01", "pieter", "I can already build stuff.", None, 0.55, 0.45),
    ("n07", "narr", "Building wasn't his problem. Finishing was. Launching was. So he forced himself to ship.",
     None, 0.8, 0.3),
    ("n08", "narr", "Project number four was a simple list of cities for people who work remotely... and it went to "
     "number one on Product Hunt.", "Project #4 was a simple list of cities for people who work remotely... and it "
     "went to #1 on Product Hunt.", 0.85, 0.3),
    ("n09", "narr", "That became Nomad List. A remote jobs board came next. Real income. One guy. No office.",
     None, 0.8, 0.3),
    ("n10", "narr", "Then, twenty twenty-two. AI image models explode. Type a sentence, get a picture.",
     "Then, 2022. AI image models explode. Type a sentence, get a picture.", 0.75, 0.35),
    ("n11", "narr", "He moves fast and launches Avatar AI: upload your selfies, get AI avatars back.", None, 0.7, 0.35),
    ("n12", "narr", "It goes viral! He says it made around a hundred and fifty thousand dollars in its first week. "
     "The most money he had ever made.", "It goes viral! He says it made around $150,000 in its first week. "
     "The most money he had ever made.", 1.0, 0.25),
    ("n13", "narr", "And then... the big players arrive. A well-funded phone app jumps on the same trend and rockets "
     "to the top of the charts.", None, 0.5, 0.45),
    ("p02", "pieter", "I quickly realized it wasn't my thing, because it was so cheesy.", None, 0.7, 0.4),
    ("n14", "narr", "Cartoon avatars were a fad. He wanted something people would actually need.", None, 0.55, 0.45),
    ("n15", "narr", "The new idea: a photo studio with no photographer. Train an AI on your selfies, then take "
     "real-looking photos of yourself anywhere.", None, 0.6, 0.4),
    ("n16", "narr", "But real photos are much harder than cartoons. Get one detail of a face wrong, and the whole "
     "picture looks off.", None, 0.55, 0.45),
    ("p03", "pieter", "It was so bad, but still people signed up to it.", None, 0.8, 0.35),
    ("n17", "narr", "And that was the signal. People wanted it even half broken. So he kept fixing it.", None, 0.7, 0.35),
    ("n18", "narr", "February twenty twenty-three: Photo AI launches. In week one, he reports about five thousand "
     "dollars a month in subscriptions.", "February 2023: Photo AI launches. In week one, he reports about $5,000 a "
     "month in subscriptions.", 0.8, 0.3),
    ("n19", "narr", "By August twenty twenty-four, he posts that it has passed a hundred thousand dollars a month.",
     "By August 2024, he posts that it has passed $100,000 a month.", 0.85, 0.3),
    ("n20", "narr", "Later he shares a new record: a hundred and fifty thousand a month, with roughly an eighty-seven "
     "percent profit margin. And the team list says...", "Later he shares a new record: $150,000 a month, with "
     "roughly an 87% profit margin. And the team list says...", 1.0, 0.25),
    ("p04", "pieter", "Employees: one. Just me, on my laptop.", "\"Employees: 1 = just me on my laptop\"", 0.5, 0.45),
    ("n21", "narr", "Here's the part the headlines skip. This was not overnight. It took about ten years and dozens "
     "of projects, and most of them didn't work.", None, 0.5, 0.45),
    ("n22", "narr", "AI didn't make him rich on its own. It was the newest tool in the hands of someone who had "
     "trained himself to ship fast, listen to people, and keep going.", None, 0.55, 0.45),
    ("n23", "narr", "One laptop. One habit. Ship it.", None, 0.9, 0.3),
    ("n24", "narr", "This is Money and Machines. Next time: another real person, another AI story.",
     "This is Money & Machines. Next time: another real person, another AI story.", 0.7, 0.35),
]

# id: (style, prompt, face reference strength, motion prompt or None, motion takes)
SHOTS = {
    "s1a": ("anime", "wide shot of a big Asian city at night in heavy rain seen from above, one small hotel window "
            "glowing warmly among dark towers", 0.0, "rain falls over the city, lights twinkle, low clouds drift", 1),
    "s1b": ("anime", f"dark hotel room at night, back view of {P} sitting at a desk with a glowing laptop, rain on the "
            "big window, a smartphone on the desk lighting up", 0.3,
            "rain streams down the window, laptop light flickers softly, the phone screen lights up", 1),
    "s2a": ("paper", "grey rainy paper city with canals, narrow Dutch houses and little bridges, paper rain strips, "
            "muted grey and blue paper", 0.0, None, 0),
    "s2b": ("paper", "tiny paper people in suits walking into tall grey paper office towers, one small paper figure "
            "with a backpack walking the other way toward a paper airplane, muted colours", 0.0, None, 0),
    "s2c": ("paper", "small paper room at night in a tropical Asian city, a tiny paper figure of a young man alone at "
            "a desk with a laptop, paper rain outside the window, dim blue light", 0.0, None, 0),
    "s2d": ("paper", "top-down view of a blank sheet of cream paper on a paper desk under a warm glowing paper desk "
            "lamp, paper pencils, cozy warm light", 0.0, None, 0),
    "s2e": ("anime", f"close-up of {PY} facing the viewer, small determined smile, laptop glow on his face, night, "
            "soft rim light, simple dark background", 0.45, None, 0),
    "s2f": ("anime", f"side view of {PY} with a laptop at a small table of a busy Asian night street cafe, warm "
            "lanterns, steam, blurred people behind", 0.35,
            "lanterns sway gently, steam rises, people pass in the blurred background, he looks at the screen", 2),
    "s3a": ("anime", f"back view of {P} with a backpack walking through a crowded night market, glowing lanterns "
            "and food stalls", 0.3, "he walks slowly away from the camera through the night market, lanterns "
            "glow, the crowd moves", 2),
    "s3b": ("anime", f"side view of {P} sitting by a big window in a bright tropical cafe with a laptop, palm trees "
            "and sunlight outside", 0.35, "palm trees sway outside, sunlight shifts, he leans back and smiles", 2),
    "s3c": ("anime", f"back view of {P} standing on a rooftop at sunset over a tropical city, arms raised in "
            "celebration, orange sky", 0.3, "warm wind moves his shirt, clouds drift, the sun glows", 2),
    "s4a": ("anime", "dark room filled with hundreds of floating glowing pictures and paintings, magical light "
            "particles, a laptop in the center", 0.0, "glowing pictures float and drift slowly, light particles "
            "swirl", 1),
    "s4b": ("anime", f"{P} at a laptop in a hotel room at night, colourful fantasy portrait avatars floating out of "
            "the screen around him, magical glow", 0.35, "colourful portraits float out of the screen and drift "
            "around him, the magical glow pulses", 2),
    "s4c": ("anime", f"{P} on a hotel balcony at night, fireworks bursting over the city, his face lit by the "
            "colours, joyful", 0.35, "fireworks burst in the sky, colourful light flickers on him", 2),
    "s4d": ("anime", "tiny figure of a man with a laptop on a rooftop at night, a gigantic glowing smartphone "
            "towering over the city behind him like a skyscraper, ominous", 0.0,
            "the giant phone glows brighter, clouds move fast, city lights flicker", 1),
    "s4e": ("anime", f"close-up of {P} facing the viewer, wry tired smile, hotel room at night, warm lamp light", 0.45,
            None, 0),
    "s4f": ("anime", f"back view of {P} walking alone down a quiet night street with neon signs, hands in pockets",
            0.3, "he walks slowly away, neon signs flicker, light rain falls", 2),
    "s5a": ("anime", "glowing laptop screen showing a grid of realistic portrait photos of people in different "
            "places, beach, office, mountains, on a dark desk", 0.0, None, 0),
    "s5b": ("anime", "laptop screen showing strange glitched distorted portraits with melted faces, funny, dark "
            "room, cold blue light", 0.0, None, 0),
    "s5c": ("anime", f"close-up of {P} laughing tiredly, facing the viewer, late night, cold laptop light on his "
            "face, messy hair", 0.45, None, 0),
    "s5d": ("anime", f"dawn light through window blinds onto a desk with many empty coffee cups and a glowing "
            f"laptop, {P} seen from behind", 0.3, "golden light stripes slowly move across the desk, steam rises "
            "from a coffee cup", 1),
    "s6a": ("anime", f"{P} at a laptop by a hotel window, snow falling outside at night, warm lamp, cozy", 0.35,
            "snow falls outside the window, warm lamp light flickers softly", 1),
    "s6b": ("anime", f"{P} at an outdoor cafe table with a laptop under blooming cherry trees in spring daylight, "
            "petals in the air", 0.35, "cherry petals drift through the air, branches sway", 1),
    "s6c": ("anime", f"{P} smiling at a laptop at a beach cafe at golden hour, ocean and palm trees behind, warm "
            "sunlight", 0.35, "waves roll in, palm leaves sway, sunlight sparkles on the sea", 2),
    "s7a": ("paper", "a tiny paper figure of a young man under a glowing paper lamp at night, paper city outside "
            "the window, paper stars, layered depth", 0.0, None, 0),
    "s7b": ("anime", f"wide shot of a beautiful beach at sunset, {P} walking along the shore with a backpack, back "
            "view, orange and purple sky", 0.3, "he walks slowly along the shore, waves wash in, clouds glow", 2),
    "s7c": ("anime", f"{P} sitting on the sand at sunset with a closed laptop, smiling at the sea, warm light on his "
            "face", 0.4, "he smiles and looks out at the sea, the breeze moves his hair, waves sparkle", 2),
}
MOTION_ORDER = ["s1b", "s3a", "s4c", "s6c", "s7b", "s4b", "s1a", "s4f", "s3b", "s2f", "s7c", "s4d", "s5d",
                "s6a", "s6b", "s4a", "s3c"]
VOICE_ONLY = False
VOICE_REFS = {"narr_male": "am_puck", "narr_female": "af_bella", "pieter": "am_michael"}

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
        words = len(j["text"].split())
        dur = len(a) / m.sr
        heard = asr({"raw": a, "sampling_rate": m.sr})["text"]
        score = difflib.SequenceMatcher(None, norm(j["text"]), norm(heard)).ratio()
        if dur > words / 1.2 + 2:  # runaway / babbling take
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
    import signal
    import subprocess
    import time
    import traceback

    os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
    OUT = "/kaggle/working/out"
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

    class Timeout(Exception):
        pass

    def on_alarm(*_):
        raise Timeout()

    signal.signal(signal.SIGALRM, on_alarm)

    # ---------------- voices (background, GPU 1)
    sh("pip install -q kokoro-onnx soundfile")
    sh("wget -q https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx "
       "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin")
    import soundfile as sf
    from kokoro_onnx import Kokoro
    kk = Kokoro("kokoro-v1.0.onnx", "voices-v1.0.bin")
    ref_text = ("Okay, so here's the thing nobody tells you about starting something new. It's messy, it's loud, "
                "and honestly? It's kind of amazing. You ready? Let's go!")
    for name, v in VOICE_REFS.items():
        a, sr = kk.create(ref_text, voice=v, speed=1.0, lang="en-us")
        sf.write(f"{OUT}/voice/ref_{name}.wav", a, sr)
    jobs = []
    for lid, spk, text, _sub, ex, cfg in LINES:
        sets = ["narr_male", "narr_female"] if spk == "narr" else ["pieter"]
        for s in sets:
            jobs.append({"name": f"{s}_{lid}", "text": text, "ex": ex, "cfg": cfg,
                         "ref": f"{OUT}/voice/ref_{s}.wav"})
    json.dump(jobs, open("/kaggle/working/cb_jobs.json", "w"))
    open("/kaggle/working/cb_run.py", "w").write(CB_SCRIPT)
    import torch
    ngpu = torch.cuda.device_count()
    log("gpus", ngpu)
    t = time.time()
    ok = sh("pip install -q uv && uv venv /kaggle/working/cbenv --python 3.11 && "
            "uv pip install --python /kaggle/working/cbenv/bin/python chatterbox-tts soundfile 'setuptools<81'")
    log("chatterbox_install", [ok, round(time.time() - t, 1)])
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONSTARTUP")}
    env["PYTHONNOUSERSITE"] = "1"
    env["CUDA_VISIBLE_DEVICES"] = "1" if ngpu > 1 else "0"
    cb_log = open(f"{OUT}/voice/chatterbox.log", "w")
    cb_cmd = ["/kaggle/working/cbenv/bin/python", "-s", "/kaggle/working/cb_run.py", f"{OUT}/voice",
              "/kaggle/working/cb_jobs.json"]
    cb = subprocess.Popen(cb_cmd, stdout=cb_log, stderr=subprocess.STDOUT, env=env) if ok and ngpu > 1 else None
    tv = time.time()
    if VOICE_ONLY:
        env["CUDA_VISIBLE_DEVICES"] = "0"
        r = subprocess.run(cb_cmd, stdout=cb_log, stderr=subprocess.STDOUT, env=env) if ok else None
        cb_log.close()
        log("voices_rc", r.returncode if r else "install failed")
        log("voices_s", round(time.time() - tv, 1))
        print(open(f"{OUT}/voice/chatterbox.log").read()[-3000:], flush=True)
        sh("rm -rf /kaggle/working/cbenv /kaggle/working/*.onnx /kaggle/working/*.bin /root/.cache/uv")
        return

    # ---------------- keyframes (GPU 0)
    sh("pip install -q -U diffusers transformers accelerate safetensors sentencepiece imageio imageio-ffmpeg")
    from diffusers import EulerDiscreteScheduler, StableDiffusionXLPipeline, UNet2DConditionModel
    from huggingface_hub import hf_hub_download
    from PIL import Image
    from safetensors.torch import load_file
    from transformers import CLIPVisionModelWithProjection
    dev = "cuda:0"
    base = "stabilityai/stable-diffusion-xl-base-1.0"
    t = time.time()
    unet = UNet2DConditionModel.from_config(base, subfolder="unet").to(dev, torch.float16)
    unet.load_state_dict(load_file(hf_hub_download("ByteDance/SDXL-Lightning", "sdxl_lightning_8step_unet.safetensors"),
                                   device=dev))
    enc = CLIPVisionModelWithProjection.from_pretrained("h94/IP-Adapter", subfolder="models/image_encoder",
                                                        torch_dtype=torch.float16)
    pipe = StableDiffusionXLPipeline.from_pretrained(base, unet=unet, image_encoder=enc, torch_dtype=torch.float16,
                                                     variant="fp16").to(dev)
    pipe.scheduler = EulerDiscreteScheduler.from_config(pipe.scheduler.config, timestep_spacing="trailing")
    pipe.set_progress_bar_config(disable=True)
    ref = pipe(REF, width=1024, height=1024, num_inference_steps=8, guidance_scale=0,
               generator=torch.Generator(dev).manual_seed(11)).images[0]
    ref.save(f"{OUT}/shots/ref_pieter.png")
    pipe.load_ip_adapter("h94/IP-Adapter", subfolder="sdxl_models",
                         weight_name="ip-adapter-plus-face_sdxl_vit-h.safetensors")
    neg_hint = ", single person"  # keeps extra characters out of character shots
    for i, (sid, (style, pr, rs, _m, _n)) in enumerate(SHOTS.items()):
        prompt = f"{ANIME if style == 'anime' else PAPER}, {pr}" + (neg_hint if rs else "")
        pipe.set_ip_adapter_scale(rs)
        for take, seed in (("a", 200 + i), ("b", 400 + i)):
            pipe(prompt, ip_adapter_image=ref, width=1344, height=768, num_inference_steps=8, guidance_scale=0,
                 generator=torch.Generator(dev).manual_seed(seed)).images[0].save(f"{OUT}/shots/{sid}_{take}.png")
    log("paint_s", round(time.time() - t, 1))
    del pipe, unet, enc
    gc.collect()
    torch.cuda.empty_cache()

    t = time.time()
    from transformers import pipeline as hf_pipeline
    depth = hf_pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf", device=0)
    for f in sorted(os.listdir(f"{OUT}/shots")):
        if f.startswith("s") and f.endswith(("_a.png", "_b.png")):
            depth(Image.open(f"{OUT}/shots/{f}"))["depth"].save(f"{OUT}/shots/{f[:-4]}_depth.png")
    del depth
    gc.collect()
    torch.cuda.empty_cache()
    log("depth_s", round(time.time() - t, 1))

    # ---------------- motion clips (GPU 0)
    from diffusers import LTXConditionPipeline
    from diffusers.pipelines.ltx.pipeline_ltx_condition import LTXVideoCondition
    from diffusers.utils import export_to_video
    t = time.time()
    vp = LTXConditionPipeline.from_pretrained("Lightricks/LTX-Video-0.9.5", torch_dtype=torch.float16)
    vp.enable_model_cpu_offload(gpu_id=0)
    vp.vae.enable_tiling()
    log("load_ltx_s", round(time.time() - t, 1))
    neg = ("worst quality, inconsistent motion, blurry, jittery, distorted face, extra limbs, extra fingers, "
           "morphing, flicker, text, watermark")
    jobs_v = [(sid, k) for k in range(2) for sid in MOTION_ORDER if SHOTS[sid][4] > k]
    for sid, k in jobs_v:
        style, _pr, _rs, motion, _n = SHOTS[sid]
        t = time.time()
        signal.alarm(14 * 60)
        try:
            img = Image.open(f"{OUT}/shots/{sid}_a.png").convert("RGB").resize((768, 448), Image.LANCZOS)
            frames = vp(conditions=[LTXVideoCondition(image=img, frame_index=0)],
                        prompt=f"{motion}. anime film, smooth natural motion, steady camera", negative_prompt=neg,
                        width=768, height=448, num_frames=145, num_inference_steps=35, guidance_scale=3.0,
                        generator=torch.Generator("cpu").manual_seed(7 + 31 * k)).frames[0]
            export_to_video(frames, f"{OUT}/shots/{sid}_m{k + 1}.mp4", fps=24)
            log(f"clip_{sid}_m{k + 1}_s", round(time.time() - t, 1))
        except Timeout:
            log(f"clip_{sid}_m{k + 1}", "skipped: over 14 minutes")
        except Exception as e:
            log(f"clip_{sid}_m{k + 1}_error", f"{type(e).__name__}: {e}"[:400])
            traceback.print_exc()
        finally:
            signal.alarm(0)
            gc.collect()
            torch.cuda.empty_cache()
        if time.time() - t0 > 9.5 * 3600:
            log("stopped_clips", "time budget")
            break
    del vp
    gc.collect()
    torch.cuda.empty_cache()

    # ---------------- finish voices
    if cb is None and ok:  # single GPU: run voices now
        cb = subprocess.Popen(cb_cmd, stdout=cb_log, stderr=subprocess.STDOUT, env=env)
    if cb is not None:
        try:
            cb.wait(timeout=max(600, 11 * 3600 - (time.time() - t0)))
        except subprocess.TimeoutExpired:
            cb.kill()
        log("voices_rc", cb.returncode)
        log("voices_s", round(time.time() - tv, 1))
    cb_log.close()
    print(open(f"{OUT}/voice/chatterbox.log").read()[-3000:], flush=True)
    log("total_s", round(time.time() - t0, 1))
    # keep only out/ in the working folder: thousands of library files make the download fail (rate limit)
    sh("rm -rf /kaggle/working/cbenv /kaggle/working/*.onnx /kaggle/working/*.bin /root/.cache/uv")


if __name__ == "__main__":
    main()
