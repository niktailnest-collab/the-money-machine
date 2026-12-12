"""Style test 3: newer free image models with business-friendly licences (Apache 2.0) on the same Episode 2 shots:
Z-Image Turbo (Tongyi-MAI) and FLUX.2 klein 4B (Black Forest Labs; only the 4B is Apache 2.0).
klein can also take the character's approved face as a reference picture. Output: out/<model>/<shot>_<k>.png"""
import json
import os
import subprocess
import time
import traceback
import urllib.request

EPISODE = None
ONLY_LINES = ""
ONLY_SHOTS = ""
REPO_RAW = "https://raw.githubusercontent.com/niktailnest-collab/the-money-machine/main"
SHOTS = ["o1", "s1", "s2", "x1", "d2", "l1"]
STYLE = ("Polished modern anime illustration, clean sharp line art, soft cel shading, rich detailed background, "
         "beautiful cinematic lighting, expressive eyes, warm skin tones, colours that look good together. ")


def main():
    os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
    subprocess.run("pip install -q -U git+https://github.com/huggingface/diffusers transformers accelerate "
                   "sentencepiece protobuf bitsandbytes", shell=True)
    import gc
    import torch
    from diffusers.quantizers import PipelineQuantizationConfig
    from diffusers import DiffusionPipeline
    from PIL import Image
    with urllib.request.urlopen(f"{REPO_RAW}/episodes/the-weekend-app/storyboard.json") as r:
        sb = json.loads(r.read().decode("utf-8"))
    faces = {}
    for k, c in sb["chars"].items():
        if c.get("face"):
            p = f"/kaggle/working/f_{k}.png"
            urllib.request.urlretrieve(f"{REPO_RAW}/char_bank/{c['face']}", p)
            faces[k] = Image.open(p).convert("RGB")
    log = {}
    for name, repo, steps, gs in (("zimage_turbo", "Tongyi-MAI/Z-Image-Turbo", 9, 0.0),
                                  ("flux2_klein4b", "black-forest-labs/FLUX.2-klein-4B", 4, 1.0)):
        t0 = time.time()
        try:
            # 4-bit weights so the big model and its text encoder fit the free 15 GB T4
            q = PipelineQuantizationConfig(quant_backend="bitsandbytes_4bit",
                                           quant_kwargs={"load_in_4bit": True, "bnb_4bit_quant_type": "nf4",
                                                         "bnb_4bit_compute_dtype": torch.bfloat16},
                                           components_to_quantize=["transformer", "text_encoder"])
            pipe = DiffusionPipeline.from_pretrained(repo, torch_dtype=torch.bfloat16, quantization_config=q)
            pipe.enable_model_cpu_offload()
            os.makedirs(f"/kaggle/working/out/{name}", exist_ok=True)
            for i, sid in enumerate(SHOTS):
                s = sb["shots"][sid]
                pr = s["prompt"]
                for k, c in sb["chars"].items():
                    pr = pr.replace("{" + k + "}", c.get("desc", k))
                kw = dict(prompt=STYLE + pr, width=1280, height=720, num_inference_steps=steps, guidance_scale=gs,
                          generator=torch.Generator("cpu").manual_seed(3100 + i))
                for take in range(2):
                    kw["generator"] = torch.Generator("cpu").manual_seed(3100 + 17 * i + take)
                    use_ref = name == "flux2_klein4b" and s.get("who") in faces and take == 1
                    try:
                        img = pipe(**kw, image=[faces[s["who"]]]).images[0] if use_ref else pipe(**kw).images[0]
                    except TypeError:
                        img = pipe(**kw).images[0]
                    img.save(f"/kaggle/working/out/{name}/{sid}_{take}{'_ref' if use_ref else ''}.png")
                print(name, sid, round(time.time() - t0), flush=True)
            log[name] = {"ok": True, "seconds": round(time.time() - t0)}
        except Exception as e:
            log[name] = {"ok": False, "error": traceback.format_exc()[-1500:]}
            print(name, "FAILED", e, flush=True)
        pipe = None
        gc.collect()
        torch.cuda.empty_cache()
    json.dump(log, open("/kaggle/working/out/log.json", "w"), indent=1)


if __name__ == "__main__":
    main()
