"""A free, open vision AI running on the Kaggle GPU itself, so judging paintings never waits for an outside quota.

Used by studio/ai.py when LOCAL_VL=1 (set by the Kaggle jobs): ai.generate(..., images=[...]) asks this model first.
Model: Qwen3-VL-8B-Instruct (Apache-2.0), loaded in 4-bit so it fits next to everything else on one free T4;
Qwen2.5-VL-7B-Instruct (Apache-2.0) if the newer one can't be loaded.
"""
import io

from PIL import Image

MODELS = ["Qwen/Qwen3-VL-8B-Instruct", "Qwen/Qwen2.5-VL-7B-Instruct"]
_m = {}


def _load():
    if _m:
        return _m["model"], _m["proc"]
    import torch
    from transformers import AutoModelForImageTextToText, AutoProcessor, BitsAndBytesConfig
    q = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_compute_dtype=torch.float16, bnb_4bit_quant_type="nf4")
    err = None
    for name in MODELS:
        try:
            model = AutoModelForImageTextToText.from_pretrained(name, quantization_config=q, device_map="cuda:0",
                                                                torch_dtype=torch.float16)
            proc = AutoProcessor.from_pretrained(name)
            _m.update(model=model, proc=proc, name=name)
            print(f"[local_vl] loaded {name}", flush=True)
            return model, proc
        except Exception as e:  # try the next model
            err = e
            print(f"[local_vl] {name} unavailable: {type(e).__name__} {str(e)[:200]}", flush=True)
    raise RuntimeError(f"no local vision model: {err}")


def _img(b, longest=1280):
    im = Image.open(io.BytesIO(b)).convert("RGB") if isinstance(b, (bytes, bytearray)) else b.convert("RGB")
    s = longest / max(im.size)
    if s < 1:
        im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
    return im


def generate(prompt, images, max_tokens=1500):
    import torch
    model, proc = _load()
    content = [{"type": "image", "image": _img(b)} for b in images] + [{"type": "text", "text": prompt}]
    msgs = [{"role": "user", "content": content}]
    inputs = proc.apply_chat_template(msgs, tokenize=True, add_generation_prompt=True, return_dict=True,
                                      return_tensors="pt").to(model.device)
    with torch.no_grad():
        out = model.generate(**inputs, max_new_tokens=min(max_tokens, 1200), do_sample=False)
    return proc.batch_decode(out[:, inputs["input_ids"].shape[1]:], skip_special_tokens=True)[0]


def name():
    return _m.get("name")
