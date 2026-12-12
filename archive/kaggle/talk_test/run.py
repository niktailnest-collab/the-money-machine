"""Runs ON Kaggle's free GPU (2x T4). Talking-scene test, painting half:

1. Paint a reference portrait for each character.
2. Paint each shot with the character's portrait as a visual reference (IP-Adapter),
   so faces and outfits stay the same from shot to shot.
3. For talking close-ups: repaint ONLY the mouth (and eyes) to get mouth-open,
   mouth-wide and eyes-closed versions -> mouth shapes for lip sync + blinks.
4. Try one real-motion shot with an image-to-video model (Wan 2.2 TI2V 5B, Apache-2.0).

Licences: SDXL base (Open RAIL++-M), SDXL-Lightning (OpenRAIL++), IP-Adapter (Apache-2.0),
MediaPipe (Apache-2.0), Wan 2.2 (Apache-2.0). All allow commercial use.
"""
import json
import os
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
import subprocess
import time
import traceback

OUT = "/kaggle/working/out"
os.makedirs(OUT, exist_ok=True)
STATS = {"steps": {}}


def log(k, v):
    STATS["steps"][k] = v
    print(k, v, flush=True)
    json.dump(STATS, open(f"{OUT}/stats.json", "w"), indent=1)


t0 = time.time()
subprocess.run("pip install -q diffusers==0.35.2 transformers accelerate safetensors mediapipe "
               "ftfy imageio imageio-ffmpeg", shell=True, check=True)
log("install_s", round(time.time() - t0, 1))

import numpy as np  # noqa: E402
import torch  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter  # noqa: E402
from diffusers import (EulerDiscreteScheduler, StableDiffusionXLInpaintPipeline,  # noqa: E402
                       StableDiffusionXLPipeline, UNet2DConditionModel)
from huggingface_hub import hf_hub_download  # noqa: E402
from safetensors.torch import load_file  # noqa: E402
from transformers import CLIPVisionModelWithProjection  # noqa: E402

STYLE = ("painterly storybook animation still, gouache brush strokes, hand-painted, "
         "warm cinematic light, muted earthy colours")
MIRA = "a 12 year old girl with two long black braids, tan skin, beige fur-collared coat, red scarf"
TOMAS = ("an old lamplighter man with a short white beard, kind wrinkled face, dark green long coat, "
         "brown flat cap")

CHAR_REF = {
    "mira": f"{STYLE}, portrait of {MIRA}, front view, gentle neutral expression, simple warm background",
    "tomas": f"{STYLE}, portrait of {TOMAS}, front view, gentle smile, simple warm background",
}
# shots: id, character for the reference, prompt, talking close-up?
SHOTS = [
    ("t01_doorway", None, f"{STYLE}, wide shot, rainy night street, an old lamplighter on a ladder lighting a street lamp, "
                          f"a small girl with black braids and a red scarf standing below looking up at him, glowing lamps, wet cobblestones", False),
    ("t02_mira_ask", "mira", f"{STYLE}, close-up of {MIRA}, looking up and to the right, curious, "
                             "rainy night, warm lamp light on her face", True),
    ("t03_tomas_answer", "tomas", f"{STYLE}, close-up of {TOMAS}, looking down and to the left, warm smile, "
                                  "holding a long lamplighter pole, rainy night, lamp glow", True),
    ("t04_mira_wow", "mira", f"{STYLE}, close-up of {MIRA}, very surprised, eyes wide open, eyebrows raised high, mouth open in amazement, "
                             "rainy night, warm lamp light on her face", True),
    ("t05_tomas_wink", "tomas", f"{STYLE}, close-up of {TOMAS}, laughing happily, eyes crinkled shut, big grin, "
                                "rainy night, lamp glow", True),
    ("t06_mira_smile", "mira", f"{STYLE}, medium shot of {MIRA}, big hopeful smile, holding a small paper "
                               "lantern, rainy night street with glowing lamps behind her", False),
]
NEG = "text, watermark, photo, 3d render"

dev = "cuda:0"
BASE = "stabilityai/stable-diffusion-xl-base-1.0"
t = time.time()
unet = UNet2DConditionModel.from_config(BASE, subfolder="unet").to(dev, torch.float16)
unet.load_state_dict(load_file(hf_hub_download("ByteDance/SDXL-Lightning",
                                               "sdxl_lightning_8step_unet.safetensors"), device=dev))
enc = CLIPVisionModelWithProjection.from_pretrained("h94/IP-Adapter", subfolder="models/image_encoder",
                                                    torch_dtype=torch.float16)
pipe = StableDiffusionXLPipeline.from_pretrained(BASE, unet=unet, image_encoder=enc, torch_dtype=torch.float16,
                                                 variant="fp16").to(dev)
pipe.scheduler = EulerDiscreteScheduler.from_config(pipe.scheduler.config, timestep_spacing="trailing")
pipe.set_progress_bar_config(disable=True)
log("load_sdxl_s", round(time.time() - t, 1))


def paint(prompt, seed, w=1344, h=768, ip=None, ip_scale=0.55):
    g = torch.Generator(dev).manual_seed(seed)
    kw = {}
    if ip is not None:
        pipe.set_ip_adapter_scale(ip_scale)
        kw["ip_adapter_image"] = ip
    return pipe(prompt=prompt, width=w, height=h, num_inference_steps=8, guidance_scale=0,
                generator=g, **kw).images[0]


# 1) character reference portraits (no IP-Adapter yet)
refs = {}
t = time.time()
for name, pr in CHAR_REF.items():
    im = paint(pr, 7 if name == "mira" else 11, 1024, 1024)
    im.save(f"{OUT}/ref_{name}.png")
    refs[name] = im
log("refs_s", round(time.time() - t, 1))

# 2) shots with IP-Adapter for consistency
# "plus-face" version copies the FACE only, not the portrait's background
pipe.load_ip_adapter("h94/IP-Adapter", subfolder="sdxl_models",
                     weight_name="ip-adapter-plus-face_sdxl_vit-h.safetensors")
shot_imgs = {}
t = time.time()
for sid, ch, pr, talk in SHOTS:
    if ch:
        im = paint(pr, 100 + len(shot_imgs), ip=refs[ch], ip_scale=0.5)
    else:
        pipe.set_ip_adapter_scale(0.0)
        im = paint(pr, 100 + len(shot_imgs), ip=refs["mira"], ip_scale=0.0)
    im.save(f"{OUT}/{sid}.png")
    shot_imgs[sid] = im
log("shots_s", round(time.time() - t, 1))
pipe.unload_ip_adapter()

# 3) mouth / eye variants by repainting only those regions
import urllib.request  # noqa: E402

import mediapipe as mp  # noqa: E402
from mediapipe.tasks.python import BaseOptions, vision  # noqa: E402

FL = "/kaggle/working/face_landmarker.task"
urllib.request.urlretrieve("https://storage.googleapis.com/mediapipe-models/face_landmarker/"
                           "face_landmarker/float16/1/face_landmarker.task", FL)
_fl = vision.FaceLandmarker.create_from_options(
    vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path=FL), num_faces=1))


def landmarks(arr):
    r = _fl.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(arr)))
    return r.face_landmarks[0] if r.face_landmarks else None


# the inpainting pipeline lives on the SECOND GPU (the first one is full)
del pipe
torch.cuda.empty_cache()
dev = "cuda:1"
unet2 = UNet2DConditionModel.from_config(BASE, subfolder="unet").to(dev, torch.float16)
unet2.load_state_dict(load_file(hf_hub_download("ByteDance/SDXL-Lightning",
                                                "sdxl_lightning_8step_unet.safetensors"), device=dev))
inpaint = StableDiffusionXLInpaintPipeline.from_pretrained(BASE, unet=unet2, torch_dtype=torch.float16,
                                                           variant="fp16").to(dev)
inpaint.scheduler = EulerDiscreteScheduler.from_config(inpaint.scheduler.config, timestep_spacing="trailing")
inpaint.set_progress_bar_config(disable=True)
MOUTH = [61, 291, 0, 17, 13, 14, 78, 308, 81, 311, 178, 402]
EYES = [33, 133, 159, 145, 362, 263, 386, 374]
VARIANTS = [("open", "mouth slightly open, talking", MOUTH, 0.62),
            ("wide", "mouth wide open, talking, teeth visible", MOUTH, 0.7),
            ("blink", "eyes closed, peaceful", EYES, 0.6)]
faces = {}
t = time.time()
for sid, ch, pr, talk in SHOTS:
    if not talk:
        continue
    im = shot_imgs[sid]
    arr = np.asarray(im)
    try:
        lm = landmarks(arr)
    except Exception as e:
        lm = None
        log(f"face_err_{sid}", str(e)[:200])
    if lm is None:
        log(f"face_{sid}", "not found")
        continue
    W, H = im.size
    faces[sid] = {}
    for vname, vtext, idx, strength in VARIANTS:
        xs = [lm[i].x * W for i in idx]
        ys = [lm[i].y * H for i in idx]
        pad = 0.45 * (max(xs) - min(xs)) + 8
        box = (min(xs) - pad, min(ys) - pad * (0.8 if vname != "blink" else 1.2),
               max(xs) + pad, max(ys) + pad * (1.1 if vname != "blink" else 0.8))
        faces[sid][vname] = [round(v) for v in box]
        mask = Image.new("L", im.size, 0)
        ImageDraw.Draw(mask).ellipse(box, fill=255)
        mask = mask.filter(ImageFilter.GaussianBlur(max(4, pad * 0.25)))
        out = inpaint(prompt=f"{pr}, {vtext}", image=im, mask_image=mask, strength=strength,
                      num_inference_steps=8, guidance_scale=0, width=W, height=H,
                      generator=torch.Generator(dev).manual_seed(5)).images[0]
        # keep everything outside the soft mask pixel-identical
        m = np.asarray(mask).astype(np.float32)[..., None] / 255
        comp = (np.asarray(out).astype(np.float32) * m + arr.astype(np.float32) * (1 - m)).astype(np.uint8)
        Image.fromarray(comp).save(f"{OUT}/{sid}__{vname}.png")
json.dump(faces, open(f"{OUT}/faces.json", "w"), indent=1)
log("variants_s", round(time.time() - t, 1))

# free the GPU for the video model
del inpaint, unet, unet2, enc
torch.cuda.empty_cache()

# 4) one real-motion shot (image -> video), on the second GPU
import signal  # noqa: E402


def _timeout(*_):
    raise TimeoutError("motion shot took longer than 30 minutes - skipped")


signal.signal(signal.SIGALRM, _timeout)
signal.alarm(30 * 60)  # hard limit so a slow model can never block the free GPU for hours
try:
    t = time.time()
    from diffusers import AutoencoderKLWan, WanImageToVideoPipeline
    from diffusers.utils import export_to_video
    mid = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"
    vae = AutoencoderKLWan.from_pretrained(mid, subfolder="vae", torch_dtype=torch.float32)
    vp = WanImageToVideoPipeline.from_pretrained(mid, vae=vae, torch_dtype=torch.float16)
    vp.enable_model_cpu_offload(gpu_id=0)
    log("load_wan_s", round(time.time() - t, 1))
    img = shot_imgs["t06_mira_smile"].resize((832, 480))
    t = time.time()
    frames = vp(image=img, prompt=f"{STYLE}, {MIRA} smiles warmly and slowly lifts the glowing paper lantern, "
                                  "her braids sway, rain falls, lamp light flickers, gentle camera push",
                negative_prompt="static, blurry, distorted face, extra limbs, text", height=480, width=832,
                num_frames=33, num_inference_steps=20, guidance_scale=5.0).frames[0]
    export_to_video(frames, f"{OUT}/t06_motion.mp4", fps=24)
    log("wan_video_s", round(time.time() - t, 1))
except Exception as e:  # keep the rest of the results even if this part fails
    log("wan_error", f"{type(e).__name__}: {e}"[:500])
    traceback.print_exc()

signal.alarm(0)
log("total_s", round(time.time() - t0, 1))
