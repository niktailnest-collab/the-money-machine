"""Modern cinematic scenes: Z-Image Turbo paints a photoreal still, Wan 2.2 5B (Apache-2.0) makes it move.
GPU 0 runs the full model, GPU 1 the 4-step distilled one, on the same stills, so quality and speed can be compared."""
import json, os, subprocess, sys, time
T0 = time.time(); W = "/kaggle/working"; OUT = W + "/out"; os.makedirs(OUT, exist_ok=True); BUDGET = 105 * 60
LOOK = (" Contemporary documentary film still, shot on a large-format digital cinema camera with a 35mm lens, natural window daylight, "
        "real skin and fabric texture, unposed, true-to-life colour, gentle contrast, shallow depth of field. Screens show no readable text. No logos, no captions.")
S = {
 "desk": ("Over-the-shoulder view from behind of a young man in a plain grey sweatshirt working alone on a laptop at a wooden desk by a big window, small modern apartment, early morning, plants, a second monitor, a mug.", "He types steadily, his shoulders move slightly, steam rises from the mug, leaves move outside the window. Slow camera push in."),
 "hands": ("Extreme close-up of hands typing on a slim silver laptop keyboard on a light oak desk, morning sun raking across the keys, iced coffee out of focus behind.", "Fingers type quickly on the keys, sunlight flickers softly. Camera slides slowly to the right."),
 "owner": ("A woman in her thirties who owns a small yoga studio stands at a bright reception counter looking down at a tablet, rolled mats on shelves, plants, large windows, morning light.", "She taps the tablet and smiles a little, people walk past out of focus behind her. Handheld camera, very slight movement."),
 "city": ("Aerial view of a modern Mediterranean coastal city at sunrise, white apartment blocks, glass towers, beach promenade and calm sea.", "The drone flies slowly forward, traffic moves along the coast road, waves roll in."),
 "balcony": ("Seen from behind, a young man in a grey sweatshirt leans on an apartment balcony rail at blue hour looking over a modern city with lit windows, laptop still open on a small table beside him.", "He breathes and shifts his weight, city lights twinkle, a light breeze moves his clothes. Camera drifts slowly to the left."),
 "office": ("Modern glass-walled office in daylight, four colleagues in casual clothes around a white table with laptops, one stands and talks, photographed through the glass with soft reflections.", "People talk and gesture naturally, reflections slide across the glass. Camera tracks slowly sideways."),
}
open(W + "/jobs.json", "w").write(json.dumps({k: [a + LOOK, b] for k, (a, b) in S.items()}))
sh = lambda c: subprocess.run(c, shell=True, check=True)
sh("pip install -q -U 'diffusers>=0.35' transformers accelerate bitsandbytes ftfy imageio imageio-ffmpeg safetensors sentencepiece peft 2>&1 | tail -2")
PAINT = r'''
import torch, json, sys
from diffusers import DiffusionPipeline
from diffusers.quantizers import PipelineQuantizationConfig
g=int(sys.argv[1]); J=json.load(open("/kaggle/working/jobs.json"))
q=PipelineQuantizationConfig(quant_backend="bitsandbytes_4bit",quant_kwargs={"load_in_4bit":True,"bnb_4bit_quant_type":"nf4","bnb_4bit_compute_dtype":torch.float32},components_to_quantize=["transformer","text_encoder"])
p=DiffusionPipeline.from_pretrained("Tongyi-MAI/Z-Image-Turbo",torch_dtype=torch.float32,quantization_config=q).to("cuda"); p.set_progress_bar_config(disable=True)
for i,(k,(a,b)) in enumerate(J.items()):
    if i%2!=g: continue
    for s in (11,12):
        p(prompt=a,width=1280,height=704,num_inference_steps=9,guidance_scale=0.0,generator=torch.Generator("cuda").manual_seed(s)).images[0].save(f"/kaggle/working/out/{k}_{s}.png"); print("still",k,s,flush=True)
'''
EMB = r'''
import torch, json
from transformers import AutoTokenizer, UMT5EncoderModel, BitsAndBytesConfig
R="Wan-AI/Wan2.2-TI2V-5B-Diffusers"; J=json.load(open("/kaggle/working/jobs.json"))
t=AutoTokenizer.from_pretrained(R,subfolder="tokenizer"); m=UMT5EncoderModel.from_pretrained(R,subfolder="text_encoder",quantization_config=BitsAndBytesConfig(load_in_8bit=True),device_map={"":0})
NEG="cartoon, painting, 3d render, overexposed, static, blurry details, subtitles, text, logo, watermark, extra fingers, deformed hands, deformed face, extra limbs, fused fingers, morphing, flicker"
def e(x):
    k=t([x],padding="max_length",max_length=512,truncation=True,return_tensors="pt").to("cuda")
    with torch.no_grad(): h=m(k.input_ids,k.attention_mask).last_hidden_state.float()
    n=int(k.attention_mask.sum()); h[:,n:]=0; return h.cpu()
torch.save(dict(neg=e(NEG),**{k:e(b+" "+a[:420]) for k,(a,b) in J.items()}),"/kaggle/working/emb.pt"); print("prompts encoded")
'''
MOVE = r'''
import torch, json, sys, time, os
from PIL import Image
from diffusers import WanImageToVideoPipeline, AutoencoderKLWan, WanTransformer3DModel, UniPCMultistepScheduler
from diffusers.utils import export_to_video
mode=sys.argv[1]; end=float(sys.argv[2]); R="Wan-AI/Wan2.2-TI2V-5B-Diffusers"; E=torch.load("/kaggle/working/emb.pt"); J=json.load(open("/kaggle/working/jobs.json")); O="/kaggle/working/out/"
src=("FastVideo/FastWan2.2-TI2V-5B-FullAttn-Diffusers" if mode=="fast" else R)
tr=WanTransformer3DModel.from_pretrained(src,subfolder="transformer",torch_dtype=torch.float16); vae=AutoencoderKLWan.from_pretrained(R,subfolder="vae",torch_dtype=torch.float32)
p=WanImageToVideoPipeline.from_pretrained(R,transformer=tr,vae=vae,text_encoder=None,tokenizer=None,image_encoder=None,image_processor=None,torch_dtype=torch.float16)
p.scheduler=UniPCMultistepScheduler.from_config(p.scheduler.config,flow_shift=5.0 if mode=="full" else 8.0); p.vae.enable_tiling(); p.enable_model_cpu_offload(); log=[]
kw=dict(num_inference_steps=22,guidance_scale=5.0) if mode=="full" else dict(num_inference_steps=4,guidance_scale=1.0)
todo=[(k,s) for s in ((11,) if mode=="full" else (11,12)) for k in J]
for k,s in todo:
    t=time.time()
    if log and time.time()+max(l["sec"] for l in log)>end: print("out of time"); break
    try:
        im=Image.open(f"{O}{k}_{s}.png").convert("RGB")
        a=dict(image=im,prompt_embeds=E[k].to("cuda",torch.float16),height=704,width=1280,num_frames=81,generator=torch.Generator("cpu").manual_seed(s),**kw)
        if mode=="full": a["negative_prompt_embeds"]=E["neg"].to("cuda",torch.float16)
        fr=p(**a).frames[0]; export_to_video(fr,f"{O}{k}_{s}_{mode}.mp4",fps=24,quality=9); log.append(dict(clip=k,seed=s,mode=mode,sec=round(time.time()-t))); print(log[-1],flush=True)
    except Exception as e: print("FAIL",k,s,type(e).__name__,str(e)[:400],flush=True); torch.cuda.empty_cache(); log.append(dict(clip=k,err=str(e)[:300],sec=60))
    json.dump(log,open(f"{O}log_{mode}.json","w"))
    if len([l for l in log if "err" in l])>=3: break
'''
for n, c in (("paint", PAINT), ("emb", EMB), ("move", MOVE)): open(f"{W}/{n}.py", "w").write(c)
env = lambda g: dict(os.environ, CUDA_VISIBLE_DEVICES=str(g), PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True")
ps = [subprocess.Popen([sys.executable, W + "/paint.py", str(g)], env=env(g)) for g in (0, 1)]; [p.wait() for p in ps]; print("stills", round(time.time() - T0), flush=True)
subprocess.run([sys.executable, W + "/emb.py"], env=env(0), check=True); print("emb", round(time.time() - T0), flush=True)
a = subprocess.Popen([sys.executable, W + "/move.py", "fast", str(T0 + BUDGET)], env=env(1)); time.sleep(150)  # loading both at once can run out of memory
b = subprocess.Popen([sys.executable, W + "/move.py", "full", str(T0 + BUDGET)], env=env(0)); a.wait(); b.wait()
json.dump(dict(seconds=round(time.time() - T0)), open(OUT + "/stats.json", "w")); subprocess.run(f"rm -f {W}/emb.pt; ls -la {OUT}", shell=True)
