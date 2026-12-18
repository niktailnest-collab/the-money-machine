"""Shared painter for every Kaggle job (film, casting, thumbnails): one place for the model and the look.

Downloaded at run time by the jobs (raw.githubusercontent.com/.../kaggle/common/painter.py) and used as:
    P = Painter(gpu=0)                      # loads Z-Image Turbo in 4-bit on that GPU (SDXL base as the fallback)
    img = P.paint(prompt, seed, people=True, w=1344, h=768)
Model: Z-Image Turbo (Tongyi-MAI, Apache-2.0) - chosen by the owner on 13 Dec 2026 after a side-by-side test.
The channel's look is written in STYLE (owner's direction: polished modern anime illustration; colours only need to
look good together). Turbo models ignore negative prompts, so "no people" goes into the prompt itself.
"""
import os

STYLE = ("Premium modern anime film still, thin even clean line weight, two-tone cel shading with soft gradient "
         "highlights, hand-painted gouache-style background with real depth, motivated cinematic light, subtle rim "
         "light, natural proportions and well-drawn hands, characters on-model, generous headroom, signs and screens "
         "without readable text, no logos. ")
EMPTY = "An empty scene with no people at all, nobody in sight: "
# Empty sets for drawn films (18 Dec 2026): the film style above talks about characters and hands, which made the
# painter put a person into "empty" rooms. Sets get a background-art style that mentions no people at all.
SET_STYLE = ("Background art for a premium modern 2D animated series: hand-painted gouache-style background, clean "
             "shapes, rich but soft colours, real depth, motivated cinematic light, signs and screens without "
             "readable text, no logos. ")
SDXL_STYLE = "anime film still, cel shaded, clean line art, cinematic lighting, highly detailed background"
SDXL_NEG = ("bad anatomy, extra fingers, deformed hands, mutated, disfigured face, two heads, blurry, lowres, text, "
            "watermark, logo, realistic photo, 3d render")


class Painter:
    def __init__(self, gpu=0, model=None):
        import torch
        self.torch = torch
        self.dev = f"cuda:{gpu}"
        self.kind = model or os.environ.get("PAINTER", "zimage")
        try:
            if self.kind == "zimage":
                self._zimage()
            else:
                self._sdxl()
        except Exception as e:  # never lose a whole job to the new model: fall back to the old one
            print(f"[painter] {self.kind} failed to load ({type(e).__name__}: {str(e)[:200]}); using SDXL", flush=True)
            self.kind = "sdxl"
            self._sdxl()
        print(f"[painter] {self.kind} on {self.dev}", flush=True)

    def _zimage(self):
        torch = self.torch
        from diffusers import DiffusionPipeline
        from diffusers.quantizers import PipelineQuantizationConfig
        # Measured on the free T4 (13 Dec 2026): fp16 overflows (black pictures), bf16 is emulated (203 s a picture),
        # fp32 maths over 4-bit weights is correct and fastest (126 s at 1280x720). PAINTER_DTYPE overrides.
        dt = {"bf16": torch.bfloat16, "fp16": torch.float16}.get(os.environ.get("PAINTER_DTYPE", ""), torch.float32)
        q = PipelineQuantizationConfig(quant_backend="bitsandbytes_4bit",
                                       quant_kwargs={"load_in_4bit": True, "bnb_4bit_quant_type": "nf4",
                                                     "bnb_4bit_compute_dtype": dt},
                                       components_to_quantize=["transformer", "text_encoder"])
        self.pipe = DiffusionPipeline.from_pretrained("Tongyi-MAI/Z-Image-Turbo", torch_dtype=dt,
                                                      quantization_config=q).to(self.dev)
        self.pipe.set_progress_bar_config(disable=True)

    def _sdxl(self):
        torch = self.torch
        from diffusers import DPMSolverMultistepScheduler, StableDiffusionXLPipeline
        self.pipe = StableDiffusionXLPipeline.from_pretrained("stabilityai/stable-diffusion-xl-base-1.0",
                                                              torch_dtype=torch.float16, variant="fp16").to(self.dev)
        self.pipe.scheduler = DPMSolverMultistepScheduler.from_config(self.pipe.scheduler.config,
                                                                      use_karras_sigmas=True)
        self.pipe.set_progress_bar_config(disable=True)

    def paint(self, prompt, seed, people=True, w=1344, h=768):
        g = self.torch.Generator(self.dev).manual_seed(int(seed))
        w, h = w // 16 * 16, h // 16 * 16
        if self.kind == "zimage":
            text = STYLE + prompt if people else \
                SET_STYLE + EMPTY + prompt + " No people, no person, no figure, no characters anywhere."
            return self.pipe(prompt=text, width=w, height=h, num_inference_steps=9, guidance_scale=0.0,
                             generator=g).images[0]
        text = f"{SDXL_STYLE}, {prompt}" + ("" if people else ", empty scene, no people")
        return self.pipe(text, negative_prompt=SDXL_NEG + ("" if not people else "") +
                         (", person, people, character" if not people else ""), width=w, height=h,
                         num_inference_steps=30, guidance_scale=6.0, generator=g).images[0]

    def free(self):
        import gc
        self.pipe = None
        gc.collect()
        self.torch.cuda.empty_cache()
