"""Runs ON Kaggle's free GPU: moving tests for the two chosen styles.
1. Cinematic anime: reference face + 5 shots (same character), 3 of them turned into motion clips (LTX-Video)
2. Paper-cut diorama: 3 shots
Every image also gets a depth map (Depth Anything V2 Small, Apache-2.0) for real parallax.
Hard time limits everywhere.
"""
import gc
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


signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(Timeout()))
subprocess.run("pip install -q -U diffusers transformers accelerate safetensors sentencepiece imageio imageio-ffmpeg",
               shell=True, check=True)

import torch  # noqa: E402
from diffusers import EulerDiscreteScheduler, StableDiffusionXLPipeline, UNet2DConditionModel  # noqa: E402
from huggingface_hub import hf_hub_download  # noqa: E402
from safetensors.torch import load_file  # noqa: E402
from transformers import CLIPVisionModelWithProjection  # noqa: E402

ANIME = ("anime key visual, cel shaded characters, highly detailed painted anime background, dramatic cinematic "
         "lighting, glowing light rays, vivid sky colours, masterpiece anime film still")
PAPER = ("layered paper cut art diorama, handcrafted paper layers with depth and soft shadows, warm light "
         "glowing through paper, intricate papercraft")
DEV = "a young man with messy black hair and a grey hoodie"
REF = f"{ANIME}, close-up portrait of {DEV}, front view, calm determined face, simple background"
# id, prompt, uses reference face, motion prompt (None = still)
SHOTS = [
    ("an1_city", f"{ANIME}, wide shot of a huge city at night in the rain seen from a rooftop, thousands of glowing "
                 "windows, neon signs, low clouds, a single small lit apartment window", False, None),
    ("an2_desk", f"{ANIME}, side view of {DEV} typing on a laptop at a cluttered desk late at night, laptop glow on "
                 "his face, city lights and rain through the big window behind him", True,
     "the young man types on the laptop, screen light flickers on his face, rain runs down the window, city lights twinkle"),
    ("an3_close", f"{ANIME}, close-up of {DEV} facing the viewer, tired but determined eyes, laptop glow on his face, "
                  "dark room, soft rim light", True, None),
    ("an4_walk", f"{ANIME}, {DEV} seen from behind walking down a rainy neon street at night with a transparent "
                 "umbrella, reflections on wet ground, glowing shop signs", True,
     "the young man walks slowly away from the camera down the rainy street holding an umbrella, rain falls, "
     "reflections ripple on the wet ground, neon signs glow"),
    ("an5_sunrise", f"{ANIME}, {DEV} standing at an open window at sunrise, smiling softly, golden morning light on "
                    "his face, city below, birds in the sky, hair moving in the breeze", True,
     "gentle breeze moves his hair and hoodie, he smiles softly, golden sunlight grows brighter, birds fly across the sky"),
    ("pc1_city", f"{PAPER}, night city skyline of paper buildings with hundreds of tiny glowing windows, paper "
                 "moon and clouds, layered depth", False, None),
    ("pc2_room", f"{PAPER}, cutaway paper room at night, a tiny paper figure of a young man working at a desk "
                 "under a glowing lamp, paper bookshelves, window with paper city behind", False, None),
    ("pc3_dawn", f"{PAPER}, paper city at sunrise, golden paper sun rising behind layered paper hills and buildings, "
                 "one window glowing warmly, paper birds", False, None),
]

dev = "cuda:0"
BASE = "stabilityai/stable-diffusion-xl-base-1.0"
t = time.time()
unet = UNet2DConditionModel.from_config(BASE, subfolder="unet").to(dev, torch.float16)
unet.load_state_dict(load_file(hf_hub_download("ByteDance/SDXL-Lightning", "sdxl_lightning_8step_unet.safetensors"),
                               device=dev))
enc = CLIPVisionModelWithProjection.from_pretrained("h94/IP-Adapter", subfolder="models/image_encoder",
                                                    torch_dtype=torch.float16)
pipe = StableDiffusionXLPipeline.from_pretrained(BASE, unet=unet, image_encoder=enc, torch_dtype=torch.float16,
                                                 variant="fp16").to(dev)
pipe.scheduler = EulerDiscreteScheduler.from_config(pipe.scheduler.config, timestep_spacing="trailing")
pipe.set_progress_bar_config(disable=True)
ref = pipe(REF, width=1024, height=1024, num_inference_steps=8, guidance_scale=0,
           generator=torch.Generator(dev).manual_seed(3)).images[0]
ref.save(f"{OUT}/ref_dev_anime.png")
pipe.load_ip_adapter("h94/IP-Adapter", subfolder="sdxl_models", weight_name="ip-adapter-plus-face_sdxl_vit-h.safetensors")
imgs = {}
for i, (sid, pr, use_ref, motion) in enumerate(SHOTS):
    pipe.set_ip_adapter_scale(0.35 if use_ref else 0.0)
    im = pipe(pr, ip_adapter_image=ref, width=1344, height=768, num_inference_steps=8, guidance_scale=0,
              generator=torch.Generator(dev).manual_seed(70 + i)).images[0]
    im.save(f"{OUT}/{sid}.png")
    imgs[sid] = im
log("paint_s", round(time.time() - t, 1))
del pipe, unet, enc
gc.collect()
torch.cuda.empty_cache()

# depth maps for parallax
t = time.time()
from transformers import pipeline as hf_pipeline  # noqa: E402
depth = hf_pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf", device=0)
for sid, im in imgs.items():
    depth(im)["depth"].save(f"{OUT}/{sid}_depth.png")
del depth
gc.collect()
torch.cuda.empty_cache()
log("depth_s", round(time.time() - t, 1))

# motion clips
from diffusers import LTXConditionPipeline  # noqa: E402
from diffusers.pipelines.ltx.pipeline_ltx_condition import LTXVideoCondition  # noqa: E402
from diffusers.utils import export_to_video  # noqa: E402

t = time.time()
vp = LTXConditionPipeline.from_pretrained("Lightricks/LTX-Video-0.9.5", torch_dtype=torch.float16)
vp.enable_model_cpu_offload()
vp.vae.enable_tiling()
log("load_ltx_s", round(time.time() - t, 1))
NEG = "worst quality, inconsistent motion, blurry, jittery, distorted face, extra limbs, morphing, text, watermark"
for sid, pr, use_ref, motion in SHOTS:
    if not motion:
        continue
    t = time.time()
    signal.alarm(15 * 60)
    try:
        frames = vp(conditions=[LTXVideoCondition(image=imgs[sid].resize((768, 448)), frame_index=0)],
                    prompt=f"{motion}. anime film, smooth natural motion", negative_prompt=NEG, width=768, height=448,
                    num_frames=97, num_inference_steps=40, guidance_scale=3.0,
                    generator=torch.Generator("cpu").manual_seed(2)).frames[0]
        export_to_video(frames, f"{OUT}/{sid}_motion.mp4", fps=24)
        log(f"clip_{sid}_s", round(time.time() - t, 1))
    except Timeout:
        log(f"clip_{sid}", "skipped: over 15 minutes")
    except Exception as e:
        log(f"clip_{sid}_error", f"{type(e).__name__}: {e}"[:400])
        traceback.print_exc()
    finally:
        signal.alarm(0)
        gc.collect()
        torch.cuda.empty_cache()
log("total_s", round(time.time() - T0, 1))
