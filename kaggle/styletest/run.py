"""Style test: the same Episode 2 shots painted by the current model (SDXL base) and by Animagine XL 4.0
(anime-tuned SDXL, CreativeML Open RAIL++-M - the same licence as SDXL base), with the owner's reference style
described in words: detailed modern anime illustration, clean line art, cel shading, dramatic clouds, one dominant
colour per scene. Output: out/<model>/<shot>_<k>.png for a side-by-side."""
import json
import os
import urllib.request

EPISODE = None
ONLY_LINES = ""
ONLY_SHOTS = ""
REPO_RAW = "https://raw.githubusercontent.com/niktailnest-collab/the-money-machine/main"
SHOTS = ["o1", "s1", "s2", "x1", "d2", "l1"]
OLD_STYLE = ("anime film still, cel shaded, clean line art, soft cinematic lighting, high detail, "
             "beautiful anime background art")
NEW_STYLE = ("masterpiece, high score, great score, absurdres, anime screencap, modern anime illustration, detailed "
             "clean line art, cel shading with soft gradients, highly detailed background, dramatic cumulus clouds, "
             "harmonious limited colour palette, expressive eyes, subtle film grain")
NEG = ("lowres, bad anatomy, bad hands, extra fingers, missing fingers, extra arms, deformed, blurry, text, "
       "watermark, logo, signature, worst quality, low quality, jpeg artifacts, 3d, realistic photo")


def main():
    import subprocess
    subprocess.run("pip install -q -U diffusers transformers accelerate", shell=True)
    import torch
    from diffusers import DPMSolverMultistepScheduler, StableDiffusionXLPipeline
    from PIL import Image
    from transformers import CLIPVisionModelWithProjection
    with urllib.request.urlopen(f"{REPO_RAW}/episodes/the-weekend-app/storyboard.json") as r:
        sb = json.loads(r.read().decode("utf-8"))
    faces = {}
    for k, c in sb["chars"].items():
        if c.get("face"):
            p = f"/kaggle/working/f_{k}.png"
            urllib.request.urlretrieve(f"{REPO_RAW}/char_bank/{c['face']}", p)
            faces[k] = Image.open(p).convert("RGB")
    blank = Image.new("RGB", (224, 224), (128, 128, 128))
    enc = CLIPVisionModelWithProjection.from_pretrained("h94/IP-Adapter", subfolder="models/image_encoder",
                                                        torch_dtype=torch.float16)
    for name, model, style, scale in (("old_sdxl", "stabilityai/stable-diffusion-xl-base-1.0", OLD_STYLE, 0.45),
                                      ("animagine4", "cagliostrolab/animagine-xl-4.0", NEW_STYLE, 0.4)):
        pipe = StableDiffusionXLPipeline.from_pretrained(model, image_encoder=enc, torch_dtype=torch.float16,
                                                         use_safetensors=True).to("cuda")
        pipe.scheduler = DPMSolverMultistepScheduler.from_config(pipe.scheduler.config, use_karras_sigmas=True)
        pipe.load_ip_adapter("h94/IP-Adapter", subfolder="sdxl_models",
                             weight_name="ip-adapter-plus-face_sdxl_vit-h.safetensors")
        os.makedirs(f"/kaggle/working/out/{name}", exist_ok=True)
        for i, sid in enumerate(SHOTS):
            s = sb["shots"][sid]
            who = s.get("who")
            pr = s["prompt"]
            for k, c in sb["chars"].items():
                pr = pr.replace("{" + k + "}", c.get("desc", k))
            pipe.set_ip_adapter_scale(scale if who else 0.0)
            for k in range(2):
                pipe(f"{style}, {pr}", negative_prompt=NEG, ip_adapter_image=faces.get(who, blank) if who else blank,
                     width=1344, height=768, num_inference_steps=28, guidance_scale=6.0,
                     generator=torch.Generator("cuda").manual_seed(3100 + 17 * i + k)
                     ).images[0].save(f"/kaggle/working/out/{name}/{sid}_{k}.png")
            print(name, sid, flush=True)
        del pipe
        torch.cuda.empty_cache()


if __name__ == "__main__":
    main()
