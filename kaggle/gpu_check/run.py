"""Runs ON Kaggle's free GPU: report the GPU, then time one SDXL-Lightning painting."""
import json, subprocess, time, os
info = {}
info["nvidia_smi"] = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                                    capture_output=True, text=True).stdout.strip()
print("GPU:", info["nvidia_smi"], flush=True)
t = time.time()
subprocess.run("pip install -q diffusers==0.35.2 transformers accelerate safetensors", shell=True, check=True)
import torch
from diffusers import EulerDiscreteScheduler, StableDiffusionXLPipeline, UNet2DConditionModel
from huggingface_hub import hf_hub_download
from safetensors.torch import load_file
BASE = "stabilityai/stable-diffusion-xl-base-1.0"
unet = UNet2DConditionModel.from_config(BASE, subfolder="unet").to("cuda", torch.float16)
unet.load_state_dict(load_file(hf_hub_download("ByteDance/SDXL-Lightning", "sdxl_lightning_8step_unet.safetensors"),
                               device="cuda"))
pipe = StableDiffusionXLPipeline.from_pretrained(BASE, unet=unet, torch_dtype=torch.float16,
                                                 variant="fp16").to("cuda")
pipe.scheduler = EulerDiscreteScheduler.from_config(pipe.scheduler.config, timestep_spacing="trailing")
info["setup_seconds"] = round(time.time() - t, 1)
prompt = ("painterly storybook animation still, gouache brush strokes, hand-painted, warm cinematic light, "
          "a 12 year old girl with two long black braids, beige fur-collared coat, red scarf, smiling, "
          "holding a glowing paper lantern in a rainy night street")
times = []
for i in range(3):
    t = time.time()
    img = pipe(prompt, width=1344, height=768, num_inference_steps=8, guidance_scale=0,
               generator=torch.Generator("cuda").manual_seed(i)).images[0]
    torch.cuda.synchronize()
    times.append(round(time.time() - t, 1))
    img.save(f"/kaggle/working/test_{i}.png")
info["paint_seconds"] = times
print(json.dumps(info), flush=True)
json.dump(info, open("/kaggle/working/gpu_check.json", "w"), indent=1)
