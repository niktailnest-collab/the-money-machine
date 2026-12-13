"""Speed test for Z-Image Turbo on the free T4: 4-bit weights kept on the GPU (no offload), bf16 vs fp16 compute.
Writes out/<mode>/<n>.png and out/bench.json (seconds per picture, black-picture check)."""
import json
import os
import subprocess
import time
import traceback

EPISODE = None
ONLY_LINES = ""
ONLY_SHOTS = ""
PROMPTS = [
    "Polished modern anime illustration, clean line art, soft cel shading, rich detailed background, cinematic "
    "lighting. A slim young Vietnamese man with messy black hair and black rectangular glasses in a plain grey "
    "t-shirt types on a laptop at a small desk at night, city lights through the window, waist up.",
    "Polished modern anime illustration, clean line art, rich detailed background, cinematic lighting. An empty "
    "scene with no people: a rainy neon street at night in Singapore, reflections on wet asphalt, nobody in sight.",
]


def main():
    os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
    subprocess.run("pip install -q -U git+https://github.com/huggingface/diffusers transformers accelerate "
                   "bitsandbytes sentencepiece", shell=True)
    import gc
    import numpy as np
    import torch
    from diffusers import DiffusionPipeline
    from diffusers.quantizers import PipelineQuantizationConfig
    res = {}
    for mode, dt, size in (("fp32_compute", torch.float32, (1280, 720)), ("bf16_1024", torch.bfloat16, (1024, 576))):
        try:
            q = PipelineQuantizationConfig(quant_backend="bitsandbytes_4bit",
                                           quant_kwargs={"load_in_4bit": True, "bnb_4bit_quant_type": "nf4",
                                                         "bnb_4bit_compute_dtype": dt},
                                           components_to_quantize=["transformer", "text_encoder"])
            pipe = DiffusionPipeline.from_pretrained("Tongyi-MAI/Z-Image-Turbo", torch_dtype=dt,
                                                     quantization_config=q).to("cuda:0")
            pipe.set_progress_bar_config(disable=True)
            os.makedirs(f"/kaggle/working/out/{mode}", exist_ok=True)
            times, black = [], 0
            for i, p in enumerate(PROMPTS * 2):
                t = time.time()
                im = pipe(prompt=p, width=size[0], height=size[1], num_inference_steps=9, guidance_scale=0.0,
                          generator=torch.Generator("cuda").manual_seed(7 + i)).images[0]
                times.append(round(time.time() - t, 1))
                black += int(np.asarray(im).mean() < 8)
                im.save(f"/kaggle/working/out/{mode}/{i}.png")
            res[mode] = {"seconds": times, "black": black, "gpu_gb": round(torch.cuda.max_memory_allocated() / 1e9, 1)}
        except Exception:
            res[mode] = {"error": traceback.format_exc()[-1500:]}
        print(mode, res[mode], flush=True)
        pipe = None
        gc.collect()
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
    json.dump(res, open("/kaggle/working/out/bench.json", "w"), indent=1)


if __name__ == "__main__":
    main()
