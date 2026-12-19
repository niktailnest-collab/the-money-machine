"""Money & Machines - generic film job. Runs ON Kaggle's free GPUs.

Reads episodes/<EPISODE>/storyboard.json from the repo, paints every shot (2 takes each with Z-Image Turbo, kaggle/common/painter.py) and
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
TAKES = 2  # Z-Image rarely misses, so 2 versions per shot (was 4 with SDXL)
PAINT_WORKER = r"""
import json, os, sys, time
cfg = json.load(open(sys.argv[1]))
from painter import Painter
P = Painter(gpu=0)  # CUDA_VISIBLE_DEVICES picks the physical GPU
for j in cfg["jobs"]:
    try:
        fd = os.open(os.path.join(cfg["claims"], j["sid"]), os.O_CREAT | os.O_EXCL)  # claim this shot
        os.close(fd)
    except FileExistsError:
        continue
    t = time.time()
    for k in range(cfg["takes"]):
        P.paint(j["prompt"], j["seed"] + k, people=j["people"]).save(os.path.join(cfg["out"], f"{j['sid']}_{k}.png"))
    print(j["sid"], round(time.time() - t, 1), flush=True)
"""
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
    short = sb.get("short") if isinstance(sb.get("short"), dict) else {}  # (the Short's own lines, S01...)
    lines = [(l["id"], l["spk"], l["text"], l.get("sub"), l["ex"], l["cfg"]) for l in sb["lines"] + short.get("lines", [])]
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
    words = []
    try:  # when each word is spoken, so subtitles follow the voice (pauses included)
        ch = asr({"raw": best[1], "sampling_rate": m.sr}, return_timestamps="word").get("chunks", [])
        words = [[round(c["timestamp"][0], 2), round(c["timestamp"][1] or c["timestamp"][0], 2)] for c in ch
                 if c.get("timestamp") and c["timestamp"][0] is not None]
    except Exception as e:
        print("word timing failed:", type(e).__name__, flush=True)
    qc[j["name"]] = {"score": round(best[0], 3), "heard": best[2], "take": best[3], "s": round(time.time() - t, 1),
                     "words": words}
    print(j["name"], qc[j["name"]], flush=True)
    json.dump(qc, open(f"{OUT}/qc.json", "w"), indent=1)
'''


MUSIC_STYLE = {
    "lofi": "lo-fi hip hop, mellow Rhodes piano, soft brushed drums, warm bass, vinyl texture",
    "orchestral": "cinematic orchestral, felt piano, strings, soft timpani, film score",
    "synthwave": "modern synthwave, warm analog synths, soft arpeggios, gated drums",
    "acoustic": "acoustic guitar, light percussion, warm upright bass, intimate",
}
MUSIC_MOOD = {
    "intro": "curious, hopeful opening, gentle pulse, 84 bpm", "title": "bold title theme, confident, 96 bpm",
    "low": "melancholic, sparse, slow, reflective, 66 bpm", "lift": "warm, rising, optimistic, 88 bpm",
    "build": "steady build, focused, momentum, 92 bpm", "hype": "triumphant, driving, energetic, 118 bpm",
    "tension": "tense, uncertain, minimal, low pulse, ticking, 90 bpm", "grind": "focused late-night work, "
    "steady groove, 80 bpm", "climb": "determined, growing, layered build, 100 bpm",
    "outro": "reflective resolution, warm, calm ending, 76 bpm",
}
MUSIC_SCRIPT = r'''
import inspect, json, sys
sys.path.insert(0, "/tmp/ace")
from acestep.handler import AceStepHandler
from acestep.llm_inference import LLMHandler
from acestep.inference import GenerationParams, GenerationConfig, generate_music
jobs = json.load(open(sys.argv[1]))
dit = AceStepHandler()
sig = inspect.signature(dit.initialize_service).parameters
kw = dict(project_root="/tmp/ace", config_path="acestep-v15-turbo", device="cuda", offload_to_cpu=False)
dit.initialize_service(**{k: v for k, v in kw.items() if k in sig})
llm = LLMHandler()
lsig = inspect.signature(llm.initialize).parameters
lkw = dict(checkpoint_dir="/tmp/ace/checkpoints", lm_model_path="acestep-5Hz-lm-0.6B", backend="pt", device="cuda")
llm.initialize(**{k: v for k, v in lkw.items() if k in lsig})
gsig = inspect.signature(generate_music).parameters
for mood, (cap, secs, seed, out) in jobs.items():
    p = GenerationParams(caption=cap, lyrics="[Instrumental]", instrumental=True, duration=secs, inference_steps=8, seed=seed)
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
        elif name == "save_dir": args[name] = out
    try:
        r = generate_music(**args)
        print("music", mood, [a.get("path") for a in getattr(r, "audios", [])], flush=True)
    except Exception as e:
        print("music", mood, "failed", type(e).__name__, str(e)[:300], flush=True)
'''


def make_music(sb, OUT, gpu="0"):
    """Original background music for this film with ACE-Step 1.5 (MIT; its outputs may be used commercially): one
    instrumental track per mood used in the film, in the film's music style (recipe). ~10 s per track on a T4.
    Saved as OUT/music/<mood>.wav; the cutter (studio/film.py) mixes them under the voices."""
    import json
    import os
    import shutil
    import subprocess
    moods = sorted({b.get("mood", "build") for b in sb["beats"]} | {"intro", "outro"})
    style = MUSIC_STYLE.get(sb.get("recipe", {}).get("music", "lofi"), MUSIC_STYLE["lofi"])
    seed = int(sb.get("seed", 3100))
    jobs = {m: (f"{style}, {MUSIC_MOOD.get(m, 'documentary underscore')}, instrumental, no vocals, background music "
                f"for a documentary, leaves room for dialogue", 120, seed + i, f"/tmp/music/{m}")
            for i, m in enumerate(moods)}
    subprocess.run("pip install -q uv", shell=True)
    if not os.path.exists("/tmp/ace"):
        subprocess.run("git clone -q --depth 1 https://github.com/ACE-Step/ACE-Step-1.5.git /tmp/ace && cd /tmp/ace && "
                       "uv sync -q", shell=True, timeout=3000)
    json.dump(jobs, open("/tmp/music_jobs.json", "w"))
    open("/tmp/music_gen.py", "w").write(MUSIC_SCRIPT)
    env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(gpu))  # (a GPU nothing else is using: 16 Dec it ran out of
    subprocess.run("cd /tmp/ace && uv run python /tmp/music_gen.py /tmp/music_jobs.json", shell=True,  # memory)
                   timeout=3600, env=env)
    os.makedirs(f"{OUT}/music", exist_ok=True)
    n = 0
    for m in moods:
        d = f"/tmp/music/{m}"
        wavs = sorted(f for f in os.listdir(d) if f.endswith(".wav")) if os.path.isdir(d) else []
        if wavs:
            shutil.copy(os.path.join(d, wavs[0]), f"{OUT}/music/{m}.wav")
            n += 1
    print(f"music: {n} of {len(moods)} moods", flush=True)


def upscale_picked(W, OUT, factor=2):
    """Crisp line art (audit, 15 Dec 2026: the soft upscaled look was the main 'AI video' tell): the chosen take of
    every shot goes through Real-ESRGAN x4plus_anime_6B (BSD-3) and is saved at 2x (2560x1440 from 1280x720);
    its depth map is resized to match and the picker's face boxes (pixels) are scaled with it."""
    import json
    import os
    import subprocess
    import cv2
    import numpy as np
    import torch
    pp = f"{OUT}/kaggle_pick.json"
    if not os.path.exists(pp):
        return
    subprocess.run("pip install -q spandrel", shell=True)
    wpath = f"{W}/anime6b.pth"
    subprocess.run(f"wget -q -O {wpath} https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.2.4/"
                   "RealESRGAN_x4plus_anime_6B.pth", shell=True)
    import spandrel
    model = spandrel.ModelLoader().load_from_file(wpath).model.cuda().eval().half()
    pick = json.load(open(pp))
    done = 0
    for sid, p in pick.items():
        if not isinstance(p, dict) or str(p.get("take", "")) in ("", "x") or p.get("src"):
            continue
        f = f"{OUT}/shots/{sid}_{p['take']}.png"
        if not os.path.exists(f):
            continue
        img = cv2.imread(f)
        h, w = img.shape[:2]
        with torch.no_grad():
            x = torch.from_numpy(img[:, :, ::-1].copy()).permute(2, 0, 1)[None].cuda().half() / 255
            y = model(x).clamp(0, 1)[0].permute(1, 2, 0).float().cpu().numpy()
        y = cv2.resize((y[:, :, ::-1] * 255).astype(np.uint8), (w * factor, h * factor), interpolation=cv2.INTER_AREA)
        cv2.imwrite(f, y)
        d = f"{OUT}/shots/{sid}_{p['take']}_depth.png"
        if os.path.exists(d):
            dm = cv2.imread(d, cv2.IMREAD_UNCHANGED)
            cv2.imwrite(d, cv2.resize(dm, (w * factor, h * factor), interpolation=cv2.INTER_CUBIC))
        if isinstance(p.get("face"), list):
            p["face"] = [v * factor for v in p["face"]]
        p["upscaled"] = factor
        done += 1
    json.dump(pick, open(pp, "w"), indent=1)
    print(f"upscaled {done} chosen pictures x{factor}", flush=True)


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

    if ONLY_LINES.strip() == "music":  # only the film's music (e.g. it failed in the full run)
        tm = time.time()
        make_music(sb, OUT)
        log("music_s", round(time.time() - tm, 1))
        n = len(os.listdir(f"{OUT}/music")) if os.path.isdir(f"{OUT}/music") else 0
        log("music_tracks", n)
        if not n:
            raise SystemExit("no music was made")
        return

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

    # ---------------- paintings (skipped when only voices are redone)
    # Z-Image Turbo via kaggle/common/painter.py. Workers claim shots one by one (a lock file per shot), so GPU 0
    # starts at once and GPU 1 joins as soon as the voices are finished: both free GPUs paint.
    if NEW_SHOTS:
        sh("pip install -q -U git+https://github.com/huggingface/diffusers transformers accelerate safetensors "
           "bitsandbytes sentencepiece")
        sh(f"wget -q -O {W}/painter.py {REPO_RAW}/kaggle/common/painter.py")
        from PIL import Image
        jobs_p = [{"sid": sid, "prompt": pr, "people": bool(who), "seed": sb.get("seed", 3100) + 37 * i}
                  for i, (sid, (pr, who)) in enumerate(NEW_SHOTS.items())]
        json.dump({"jobs": jobs_p, "takes": TAKES, "out": f"{OUT}/shots", "claims": f"{W}/claims"},
                  open(f"{W}/paint_jobs.json", "w"))
        os.makedirs(f"{W}/claims", exist_ok=True)
        open(f"{W}/paint_worker.py", "w").write(PAINT_WORKER)
        t = time.time()

        def worker(gpu):
            e = dict(os.environ, CUDA_VISIBLE_DEVICES=str(gpu), PYTHONPATH=W)
            return subprocess.Popen(f"python {W}/paint_worker.py {W}/paint_jobs.json", shell=True, env=e,
                                    stdout=open(f"{OUT}/paint_gpu{gpu}.log", "w"), stderr=subprocess.STDOUT)
        workers = [worker(0)]
        while any(w.poll() is None for w in workers):
            if ngpu > 1 and len(workers) == 1 and (vp is None or vp.poll() is not None):
                workers.append(worker(1))  # voices are done: the second GPU paints too
            time.sleep(20)
        log("paint_s", round(time.time() - t, 1))
        log("paint_rc", [w.returncode for w in workers])
        for g in range(len(workers)):
            print(open(f"{OUT}/paint_gpu{g}.log").read()[-1500:], flush=True)
        gc.collect()
        if sb.get("style") != "cartoon":  # (drawn films never use depth maps: their sets are flat backdrops)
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
        try:
            tu = time.time()
            upscale_picked(W, OUT)
            log("upscale_s", round(time.time() - tu, 1))
        except Exception as e:  # never lose the film over the upscaler: the original pictures are kept
            print("upscaler failed:", type(e).__name__, e, flush=True)
    if not ONLY_LINES and not ONLY_SHOTS:  # a full film: original music for it (skipped on partial redos)
        try:
            tm = time.time()
            gc.collect()
            try:
                import torch
                torch.cuda.empty_cache()
            except Exception:
                pass
            make_music(sb, OUT, gpu="1" if ngpu > 1 else "0")
            log("music_s", round(time.time() - tm, 1))
        except Exception as e:  # the cutter falls back to its own simple score
            print("music failed:", type(e).__name__, e, flush=True)
        log("pick_s", round(time.time() - tp, 1))
    log("total_s", round(time.time() - t0, 1))
    sh(f"rm -rf {W}/cbenv /root/.cache/uv {W}/*.py {W}/*.json {W}/*.wav {W}/*.png")


if __name__ == "__main__":
    main()
