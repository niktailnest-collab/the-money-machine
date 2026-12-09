"""Paint character references and shots for the talking test v2 (CPU or GPU).

python paint_v2.py refs <out_dir>
python paint_v2.py shot <out_dir> <shot_id> <refs_dir>
"""
import os
import sys
import time

import torch
from diffusers import EulerDiscreteScheduler, StableDiffusionXLPipeline, UNet2DConditionModel
from huggingface_hub import hf_hub_download
from PIL import Image
from safetensors.torch import load_file
from transformers import CLIPVisionModelWithProjection

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scene_v2 import REFS, SHOTS  # noqa: E402

BASE = "stabilityai/stable-diffusion-xl-base-1.0"
DEV = "cuda" if torch.cuda.is_available() else "cpu"
DT = torch.float16 if DEV == "cuda" else torch.float32


def load(with_ip):
    torch.set_num_threads(os.cpu_count())
    unet = UNet2DConditionModel.from_config(BASE, subfolder="unet")
    unet.load_state_dict(load_file(hf_hub_download("ByteDance/SDXL-Lightning",
                                                   "sdxl_lightning_8step_unet.safetensors")))
    kw = {}
    if with_ip:
        kw["image_encoder"] = CLIPVisionModelWithProjection.from_pretrained(
            "h94/IP-Adapter", subfolder="models/image_encoder", torch_dtype=DT)
    pipe = StableDiffusionXLPipeline.from_pretrained(BASE, unet=unet.to(DT), torch_dtype=DT, variant="fp16",
                                                     use_safetensors=True, **kw).to(DEV)
    pipe.scheduler = EulerDiscreteScheduler.from_config(pipe.scheduler.config, timestep_spacing="trailing")
    pipe.set_progress_bar_config(disable=True)
    if with_ip:
        pipe.load_ip_adapter("h94/IP-Adapter", subfolder="sdxl_models",
                             weight_name="ip-adapter-plus-face_sdxl_vit-h.safetensors")
    return pipe


def main():
    mode, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    t = time.time()
    if mode == "refs":
        pipe = load(False)
        for i, (name, pr) in enumerate(REFS.items()):
            img = pipe(prompt=pr, width=1024, height=1024, num_inference_steps=8, guidance_scale=0,
                       generator=torch.Generator(DEV).manual_seed(21 + i)).images[0]
            img.save(os.path.join(out, f"ref_{name}.png"))
            print(f"[paint] ref {name} {time.time() - t:.0f}s", flush=True)
        return
    sid, refs = sys.argv[3], sys.argv[4]
    ch, pr = SHOTS[sid]
    pipe = load(True)
    kw = {}
    if ch:
        pipe.set_ip_adapter_scale(0.4)
        kw["ip_adapter_image"] = Image.open(os.path.join(refs, f"ref_{ch}.png")).convert("RGB")
    else:
        pipe.set_ip_adapter_scale(0.0)
        kw["ip_adapter_image"] = Image.new("RGB", (224, 224), (128, 128, 128))
    img = pipe(prompt=pr, width=1344, height=768, num_inference_steps=8, guidance_scale=0,
               generator=torch.Generator(DEV).manual_seed(300 + sorted(SHOTS).index(sid)), **kw).images[0]
    img.save(os.path.join(out, f"{sid}.png"))
    print(f"[paint] {sid} {time.time() - t:.0f}s", flush=True)


if __name__ == "__main__":
    main()
