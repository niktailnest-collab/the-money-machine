"""Paint one or more story shots with SDXL + SDXL-Lightning (8-step) on CPU,
then estimate a depth map with Depth Anything V2 Small, for parallax motion.

Licences: SDXL base 1.0 = CreativeML Open RAIL++-M, SDXL-Lightning = OpenRAIL++
(both allow commercial use within their use restrictions); Depth Anything V2
Small = Apache-2.0.

python paint.py <out_dir> <shot index> [<shot index> ...] [--seeds 2]
"""
import argparse
import json
import os
import sys
import time

import torch
from diffusers import EulerDiscreteScheduler, StableDiffusionXLPipeline, UNet2DConditionModel
from huggingface_hub import hf_hub_download
from safetensors.torch import load_file

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from story import NEGATIVE, SHOTS, STYLE  # noqa: E402

BASE = "stabilityai/stable-diffusion-xl-base-1.0"
LIGHTNING = ("ByteDance/SDXL-Lightning", "sdxl_lightning_8step_unet.safetensors")
W, H = 1344, 768


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("shots", nargs="+", type=int)
    ap.add_argument("--seeds", type=int, default=2)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    torch.set_num_threads(os.cpu_count())
    t0 = time.time()
    unet = UNet2DConditionModel.from_config(BASE, subfolder="unet")
    unet.load_state_dict(load_file(hf_hub_download(*LIGHTNING)))
    pipe = StableDiffusionXLPipeline.from_pretrained(BASE, unet=unet, torch_dtype=torch.float32,
                                                     variant="fp16", use_safetensors=True)
    pipe.scheduler = EulerDiscreteScheduler.from_config(pipe.scheduler.config, timestep_spacing="trailing")
    pipe.set_progress_bar_config(disable=True)
    load_s = time.time() - t0
    from transformers import pipeline as hf_pipeline
    depth = hf_pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf")
    stats = {"load_seconds": round(load_s, 1), "images": []}
    for si in a.shots:
        shot = SHOTS[si]
        prompt = f"{shot['prompt']}, {STYLE}"
        for seed in range(a.seeds):
            t = time.time()
            g = torch.Generator("cpu").manual_seed(1000 + si * 10 + seed)
            img = pipe(prompt=prompt, negative_prompt=NEGATIVE, width=W, height=H,
                       num_inference_steps=8, guidance_scale=0, generator=g).images[0]
            name = f"{shot['id']}_v{seed}"
            img.save(os.path.join(a.out, name + ".png"))
            gen_s = time.time() - t
            d = depth(img)["depth"]
            d.save(os.path.join(a.out, name + "_depth.png"))
            stats["images"].append({"name": name, "paint_seconds": round(gen_s, 1)})
            print(f"[paint] {name} {gen_s:.0f}s", flush=True)
    json.dump(stats, open(os.path.join(a.out, f"stats_{a.shots[0]:02d}.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
