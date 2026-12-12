"""Paint the scene in one style (2 versions) on a free GitHub CPU.
python paint_style.py <style_key> <out_dir>
"""
import gc
import os
import sys
import time

import torch
from diffusers import EulerDiscreteScheduler, StableDiffusionXLPipeline, UNet2DConditionModel
from huggingface_hub import hf_hub_download
from safetensors.torch import load_file

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from styles import SCENE, STYLES  # noqa: E402

BASE = "stabilityai/stable-diffusion-xl-base-1.0"


def main(key, out):
    os.makedirs(out, exist_ok=True)
    torch.set_num_threads(os.cpu_count())
    t = time.time()
    unet = UNet2DConditionModel.from_config(BASE, subfolder="unet")
    unet.load_state_dict(load_file(hf_hub_download("ByteDance/SDXL-Lightning", "sdxl_lightning_8step_unet.safetensors")))
    pipe = StableDiffusionXLPipeline.from_pretrained(BASE, unet=unet, torch_dtype=torch.float32, variant="fp16",
                                                     use_safetensors=True)
    pipe.scheduler = EulerDiscreteScheduler.from_config(pipe.scheduler.config, timestep_spacing="trailing")
    pipe.set_progress_bar_config(disable=True)
    style = STYLES[key][1]
    prompt = f"{style}, {SCENE}"  # style first: the model reads only the first ~75 tokens
    pe, _, ppe, _ = pipe.encode_prompt(prompt=prompt, device="cpu", num_images_per_prompt=1,
                                       do_classifier_free_guidance=False)
    pipe.text_encoder = pipe.text_encoder_2 = None
    gc.collect()
    for seed in (1, 2):
        img = pipe(prompt_embeds=pe, pooled_prompt_embeds=ppe, width=1344, height=768, num_inference_steps=8,
                   guidance_scale=0, generator=torch.Generator("cpu").manual_seed(seed)).images[0]
        img.save(os.path.join(out, f"{key}_v{seed}.png"))
        print(f"[style] {key} v{seed} {time.time() - t:.0f}s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
