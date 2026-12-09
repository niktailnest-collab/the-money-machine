"""Runs ON Kaggle's free GPU. Action test for a vertical Short in the painted style:
1. paint a reference portrait of the (fictional) founder, then 7 vertical keyframes that keep his face
2. turn the action keyframes into 4-second moving clips with LTX-Video (image -> video)

Licences: SDXL (Open RAIL++-M), SDXL-Lightning (OpenRAIL++), IP-Adapter (Apache-2.0),
LTX-Video 2B 0.9.5 (Open RAIL-M; newer LTX versions: free under $10M company revenue).
Every heavy step has a hard time limit so the free GPU is never blocked for hours.
"""
import json
import os
import signal
import subprocess
import time
import traceback

os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
OUT = "/kaggle/working/out"
os.makedirs(OUT, exist_ok=True)
STATS = {"steps": {}}
T0 = time.time()


def log(k, v):
    STATS["steps"][k] = v
    print(k, v, flush=True)
    json.dump(STATS, open(f"{OUT}/stats.json", "w"), indent=1)


class Timeout(Exception):
    pass


def _alarm(*_):
    raise Timeout()


signal.signal(signal.SIGALRM, _alarm)

subprocess.run("pip install -q -U diffusers transformers accelerate safetensors sentencepiece imageio imageio-ffmpeg",
               shell=True, check=True)
log("install_s", round(time.time() - T0, 1))

import torch  # noqa: E402
from diffusers import EulerDiscreteScheduler, StableDiffusionXLPipeline, UNet2DConditionModel  # noqa: E402
from huggingface_hub import hf_hub_download  # noqa: E402
from PIL import Image  # noqa: E402
from safetensors.torch import load_file  # noqa: E402
from transformers import CLIPVisionModelWithProjection  # noqa: E402

STYLE = ("storybook gouache painting, visible brush strokes, soft painterly shapes, warm muted colours, "
         "cinematic lighting, picture book illustration")
DEV_LOOK = "a young man in his late 20s with short messy black hair, light stubble, grey hoodie"
REF = f"{STYLE}, portrait of {DEV_LOOK}, front view, tired but determined expression, simple dark background"
# id, keyframe prompt, motion prompt (None = still shot)
SHOTS = [
    ("a1_pacing", f"{STYLE}, vertical shot, {DEV_LOOK} pacing anxiously in a tiny dark apartment at 3am, mid-stride, hands on his head, "
                  "lit only by a laptop screen, cluttered desk, rain on the window",
     "the young man paces slowly across the small dark room and rubs his face with both hands, laptop light "
     "flickers, rain streaks down the window"),
    ("a2_slam", f"{STYLE}, vertical shot, {DEV_LOOK} at a desk, angry and exhausted, slamming the lid of a "
                "glowing laptop shut, dark room at night",
     "the frustrated young man slams the laptop lid shut and stands up from the chair, the room goes darker"),
    ("a3_walk_rain", f"{STYLE}, vertical shot, {DEV_LOOK} walking alone down a rainy city street at night, "
                     "neon signs and street lights reflecting on wet pavement, hood up",
     "the young man walks towards the camera down the rainy street, hood up, rain falling, reflections "
     "shimmer on the wet pavement, neon lights glow"),
    ("a4_idea", f"{STYLE}, vertical close-up of {DEV_LOOK} in the rain, eyes wide open, mouth open in surprise, sudden idea, "
                "street light glowing above him", None),
    ("a5_run", f"{STYLE}, vertical shot, {DEV_LOOK} sprinting through a rainy street at night, side view, mid-stride, "
               "splashing through puddles, laughing with excitement, city lights behind",
     "the young man runs fast through the rainy street, splashing through puddles, excited smile, camera "
     "follows him"),
    ("a6_typing", f"{STYLE}, vertical shot, {DEV_LOOK} typing fast on a laptop at a desk, early morning light "
                  "through the window, coffee cups, focused smile",
     "the young man types very fast on the laptop, glances at the screen and grins, morning light grows "
     "brighter through the window, steam rises from the coffee"),
    ("a7_sunrise", f"{STYLE}, vertical shot, {DEV_LOOK} holding up a phone with a glowing notification, huge joyful "
                   "grin, laughing, golden sunrise over the city through a window behind him", None),
]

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

t = time.time()
ref = pipe(REF, width=1024, height=1024, num_inference_steps=8, guidance_scale=0,
           generator=torch.Generator(dev).manual_seed(5)).images[0]
ref.save(f"{OUT}/ref_dev.png")
pipe.load_ip_adapter("h94/IP-Adapter", subfolder="sdxl_models",
                     weight_name="ip-adapter-plus-face_sdxl_vit-h.safetensors")
pipe.set_ip_adapter_scale(0.35)
keys = {}
for i, (sid, pr, motion) in enumerate(SHOTS):
    im = pipe(pr, ip_adapter_image=ref, width=768, height=1344, num_inference_steps=8, guidance_scale=0,
              generator=torch.Generator(dev).manual_seed(40 + i)).images[0]
    im.save(f"{OUT}/{sid}.png")
    keys[sid] = im
log("paint_s", round(time.time() - t, 1))
del pipe, unet, enc
import gc  # noqa: E402
gc.collect()
torch.cuda.empty_cache()
log("gpu_free_gb_after_paint", round(torch.cuda.mem_get_info()[0] / 1e9, 2))

# ---- image -> video
from diffusers.utils import export_to_video  # noqa: E402

vp, used = None, None
t = time.time()
for mid, cls in (("Lightricks/LTX-Video-0.9.5", "LTXConditionPipeline"),
                 ("Lightricks/LTX-Video-0.9.5", "LTXImageToVideoPipeline"),
                 ("Lightricks/LTX-Video", "LTXImageToVideoPipeline")):
    try:
        import diffusers
        P = getattr(diffusers, cls)
        vp = P.from_pretrained(mid, torch_dtype=torch.float16)
        vp.enable_model_cpu_offload()
        vp.vae.enable_tiling()  # decode the video in tiles: the full decode does not fit a 15 GB T4
        used = f"{mid} / {cls}"
        break
    except Exception as e:
        log(f"load_fail_{cls}_{mid.split('/')[-1]}", f"{type(e).__name__}: {e}"[:300])
log("video_model", used)
log("load_video_s", round(time.time() - t, 1))

NEG = "worst quality, inconsistent motion, blurry, jittery, distorted face, extra limbs, morphing, text"
W, H, NF = 512, 896, 73  # vertical, 3 seconds at 24 fps
for sid, pr, motion in SHOTS:
    if not motion or vp is None:
        continue
    t = time.time()
    signal.alarm(15 * 60)
    try:
        img = keys[sid].resize((W, H))
        prompt = f"{motion}. {STYLE}, smooth natural motion"
        if used.endswith("LTXConditionPipeline"):
            from diffusers.pipelines.ltx.pipeline_ltx_condition import LTXVideoCondition
            frames = vp(conditions=[LTXVideoCondition(image=img, frame_index=0)], prompt=prompt,
                        negative_prompt=NEG, width=W, height=H, num_frames=NF, num_inference_steps=40,
                        guidance_scale=3.0, generator=torch.Generator("cpu").manual_seed(1)).frames[0]
        else:
            frames = vp(image=img, prompt=prompt, negative_prompt=NEG, width=W, height=H, num_frames=NF,
                        num_inference_steps=40, guidance_scale=3.0,
                        generator=torch.Generator("cpu").manual_seed(1)).frames[0]
        export_to_video(frames, f"{OUT}/{sid}_motion.mp4", fps=24)
        log(f"clip_{sid}_s", round(time.time() - t, 1))
    except Timeout:
        log(f"clip_{sid}_s", "skipped: over 15 minutes")
    except Exception as e:
        log(f"clip_{sid}_error", f"{type(e).__name__}: {e}"[:400])
        traceback.print_exc()
    finally:
        signal.alarm(0)
        gc.collect()
        torch.cuda.empty_cache()
    if time.time() - T0 > 3.5 * 3600:
        log("stopped", "overall 3.5 hour limit")
        break
log("total_s", round(time.time() - T0, 1))
