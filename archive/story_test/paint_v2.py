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


def face_embeds(ref_path):
    """Encode the reference face first, then free the big image encoder (saves ~3 GB of memory)."""
    from transformers import CLIPImageProcessor
    enc = CLIPVisionModelWithProjection.from_pretrained("h94/IP-Adapter", subfolder="models/image_encoder",
                                                        torch_dtype=DT).to(DEV)
    px = CLIPImageProcessor()(Image.open(ref_path).convert("RGB"), return_tensors="pt").pixel_values.to(DEV, DT)
    with torch.no_grad():
        h = enc(px, output_hidden_states=True).hidden_states[-2]   # 1 x 257 x 1280 (what "plus" adapters use)
    del enc
    import gc
    gc.collect()
    return [h.unsqueeze(0)]


def load(with_ip):
    torch.set_num_threads(os.cpu_count())
    unet = UNet2DConditionModel.from_config(BASE, subfolder="unet")
    unet.load_state_dict(load_file(hf_hub_download("ByteDance/SDXL-Lightning",
                                                   "sdxl_lightning_8step_unet.safetensors")))
    pipe = StableDiffusionXLPipeline.from_pretrained(BASE, unet=unet.to(DT), torch_dtype=DT, variant="fp16",
                                                     use_safetensors=True).to(DEV)
    pipe.scheduler = EulerDiscreteScheduler.from_config(pipe.scheduler.config, timestep_spacing="trailing")
    pipe.set_progress_bar_config(disable=True)
    return pipe


def add_ip(pipe):
    if True:
        pipe.load_ip_adapter("h94/IP-Adapter", subfolder="sdxl_models", image_encoder_folder=None,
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
    kw = {}
    if ch:
        kw["ip_adapter_image_embeds"] = face_embeds(os.path.join(refs, f"ref_{ch}.png"))
    pipe = load(False)
    # encode the prompt once, then drop the text encoders to free ~3 GB before painting
    pe, _, ppe, _ = pipe.encode_prompt(prompt=pr, device=DEV, num_images_per_prompt=1,
                                       do_classifier_free_guidance=False)
    pipe.text_encoder = None
    pipe.text_encoder_2 = None
    import gc
    gc.collect()
    if ch:
        add_ip(pipe)
        pipe.set_ip_adapter_scale(0.4)
    img = pipe(prompt_embeds=pe, pooled_prompt_embeds=ppe, width=1344, height=768, num_inference_steps=8, guidance_scale=0,
               generator=torch.Generator(DEV).manual_seed(300 + sorted(SHOTS).index(sid)), **kw).images[0]
    img.save(os.path.join(out, f"{sid}.png"))
    print(f"[paint] {sid} {time.time() - t:.0f}s", flush=True)


if __name__ == "__main__":
    main()
