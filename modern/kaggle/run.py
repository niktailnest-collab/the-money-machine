"""Modern cinematic scenes: Z-Image Turbo paints a photoreal still, Wan 2.2 5B (Apache-2.0) makes it move.
GPU 0 runs the full model, GPU 1 the 4-step distilled one, on the same stills, so quality and speed can be compared."""
import json, os, subprocess, sys, time
T0 = time.time(); W = "/kaggle/working"; OUT = W + "/out"; os.makedirs(OUT, exist_ok=True); BUDGET = 45 * 60
LOOK = (" Candid editorial photograph, 35mm look, natural daylight, real skin and fabric texture, unposed, true-to-life colour, "
        "gentle contrast, shallow depth of field. Screens show no readable text. No logos, no captions.")  # never name a camera: it gets painted into the room
S = {
 "owner": ("A woman in her thirties who owns a small yoga studio stands at a bright white reception counter looking down at a tablet, rolled mats on wooden shelves, plants, large windows, morning light.", "She taps the tablet, looks up and smiles a little, soft morning light. Handheld, very slight movement."),
 "tablet": ("Close-up over the shoulder of a woman holding a tablet with a simple blurred booking calendar on it, bright yoga studio with people unrolling mats softly out of focus behind.", "Her finger scrolls and taps the screen, people move softly in the background. Slow push in."),
 "desk": ("Over-the-shoulder view from behind of a young man in a plain grey sweatshirt working alone on a laptop at a wooden desk by a big window, small modern apartment, early morning, plants, a mug.", "He types steadily, his shoulders move slightly, leaves sway gently by the window. Slow push in."),
 "balcony": ("Seen from behind, a young man in a grey sweatshirt leans on an apartment balcony rail at blue hour looking over a modern city with lit windows, his laptop still open on a small table beside him.", "He breathes and shifts his weight, a light breeze moves his hair and clothes, city lights twinkle. Slow drift to the left."),
 "night": ("Side view of a young man in a grey sweatshirt alone at a desk late in the evening, warm desk lamp, laptop light on his face turned mostly away, dark apartment window with city lights behind.", "He rubs his forehead, then goes back to typing. Very slow push in."),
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
    for s in (21,):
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
import torch.nn.functional as F
_sdpa=F.scaled_dot_product_attention
def sliced(query,key,value,attn_mask=None,dropout_p=0.0,is_causal=False,scale=None,**kw):
    """The T4 has no memory-saving attention for this model: do long sequences a slice of queries at a time."""
    q,k,v=query,key,value
    if q.shape[-2]*k.shape[-2]<4e7 or attn_mask is not None: return _sdpa(q,k,v,attn_mask=attn_mask,dropout_p=dropout_p,is_causal=is_causal,scale=scale)
    sc=scale or q.shape[-1]**-0.5; kt=k.transpose(-2,-1); out=torch.empty_like(q)
    for i in range(0,q.shape[-2],640): out[:,:,i:i+640]=torch.matmul(torch.matmul(q[:,:,i:i+640]*sc,kt).float().softmax(-1).to(v.dtype),v)
    return out
F.scaled_dot_product_attention=sliced; torch.nn.functional.scaled_dot_product_attention=sliced
mode=sys.argv[1]; end=float(sys.argv[2]); R="Wan-AI/Wan2.2-TI2V-5B-Diffusers"; E=torch.load("/kaggle/working/emb.pt"); J=json.load(open("/kaggle/working/jobs.json")); O="/kaggle/working/out/"
src=("FastVideo/FastWan2.2-TI2V-5B-FullAttn-Diffusers" if mode=="fast" else R)
tr=WanTransformer3DModel.from_pretrained(src,subfolder="transformer",torch_dtype=torch.float16); vae=AutoencoderKLWan.from_pretrained(R,subfolder="vae",torch_dtype=torch.float32)
p=WanImageToVideoPipeline.from_pretrained(R,transformer=tr,vae=vae,text_encoder=None,tokenizer=None,image_encoder=None,image_processor=None,torch_dtype=torch.float16)
p.scheduler=UniPCMultistepScheduler.from_config(p.scheduler.config,flow_shift=5.0 if mode=="full" else 8.0); p.vae.to("cuda"); p.vae.enable_tiling(); log=[]
p.transformer.enable_group_offload(onload_device=torch.device("cuda"),offload_device=torch.device("cpu"),offload_type="block_level",num_blocks_per_group=2)  # 10 GB of weights don't fit beside the picture: stream them
LADDER=[(704,1280,81),(704,1280,49),(544,960,81)]; rung=0
kw=dict(num_inference_steps=16,guidance_scale=5.0) if mode=="full" else dict(num_inference_steps=4,guidance_scale=1.0)
todo=[(k,s) for s in (21,) for k in J]+([(k,22) for k in J] if mode=="fast" else [])
todo=list(todo)
while todo:
    k,s=todo[0]; t=time.time()
    if any("clip" in l and "err" not in l for l in log) and time.time()+max(l["sec"] for l in log)>end: print("out of time"); break
    try:
        im=Image.open(f"{O}{k}_21.png").convert("RGB"); h,w,n=LADDER[rung]; im=im.resize((w,h))
        a=dict(image=im,prompt_embeds=E[k].to("cuda",torch.float16),height=h,width=w,num_frames=n,generator=torch.Generator("cpu").manual_seed(s),**kw)
        if mode=="full": a["negative_prompt_embeds"]=E["neg"].to("cuda",torch.float16)
        torch.cuda.reset_peak_memory_stats(); fr=p(**a).frames[0]; export_to_video(fr,f"{O}{k}_{s}_{mode}.mp4",fps=24,quality=9); log.append(dict(clip=k,seed=s,mode=mode,size=[w,h,n],sec=round(time.time()-t),gb=round(torch.cuda.max_memory_allocated()/1e9,1))); print(log[-1],flush=True); todo.pop(0)
    except Exception as e:
        import traceback; traceback.print_exc(); print("FAIL",k,s,rung,str(e)[:300],flush=True); log.append(dict(clip=k,err=str(e)[:300],sec=30)); rung+=1
        if rung>=len(LADDER): break
    import gc; gc.collect(); torch.cuda.empty_cache(); json.dump(log,open(f"{O}log_{mode}.json","w"))
'''
for n, c in (("paint", PAINT), ("emb", EMB), ("move", MOVE)): open(f"{W}/{n}.py", "w").write(c)
env = lambda g: dict(os.environ, CUDA_VISIBLE_DEVICES=str(g), PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True")
REUSE = "https://github.com/niktailnest-collab/the-money-machine/releases/download/modern-clips-2/a.zip"  # stills already painted
if REUSE: subprocess.run(f"curl -sL -o /tmp/a.zip {REUSE} && unzip -q -o /tmp/a.zip -d /tmp/a && cp /tmp/a/out/out/*.png {OUT}/", shell=True, check=True)
else:
    ps = [subprocess.Popen([sys.executable, W + "/paint.py", str(g)], env=env(g)) for g in (0, 1)]; [p.wait() for p in ps]
print("stills", round(time.time() - T0), flush=True)
subprocess.run([sys.executable, W + "/emb.py"], env=env(0), check=True); print("emb", round(time.time() - T0), flush=True)
a = subprocess.Popen([sys.executable, W + "/move.py", "fast", str(T0 + BUDGET)], env=env(1)); time.sleep(150)  # loading both at once can run out of memory
b = subprocess.Popen([sys.executable, W + "/move.py", "full", str(T0 + BUDGET)], env=env(0)); a.wait(); b.wait()
json.dump(dict(seconds=round(time.time() - T0)), open(OUT + "/stats.json", "w")); subprocess.run(f"rm -f {W}/emb.pt; ls -la {OUT}", shell=True)
