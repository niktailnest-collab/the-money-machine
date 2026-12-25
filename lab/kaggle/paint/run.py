"""Painted scenes, collage pieces and depth maps (Z-Image Turbo + Depth Anything V2 Small, both Apache-2.0), then two moving shots (Wan 2.2 5B)."""
import json, os, subprocess, sys, time
T0 = time.time(); W = "/kaggle/working"; OUT = W + "/out"; os.makedirs(OUT, exist_ok=True)
INK = (" Contemporary editorial illustration for a business magazine cover, bold flat shapes with crisp hard-edged light and shadow, subtle print grain, limited palette of deep ink navy, warm cream and one vivid orange, "
       "confident modern composition, cinematic wide shot, set in the present day. No text, no letters, no logos.")
CUT = (" Studio product photograph on a plain pure white background, single object centred, whole object visible, even soft light, crisp edges, true-to-life colour. No text, no logos.")
PHO = (" Candid editorial photograph, 35mm look, real skin and fabric texture, unposed, true-to-life colour, shallow depth of field. Screens show no readable text. No logos, no captions.")
S = {
 "cut_p00": ('Full-body photo of a young male software developer in a green hoodie holding a phone, standing straight, facing the camera, whole body from head to shoes visible, one person only.', CUT),
 "cut_p01": ('Full-body photo of an older woman teacher in a mustard cardigan holding a tablet, standing straight, facing the camera, whole body from head to shoes visible, one person only.', CUT),
 "cut_p02": ('Full-body photo of a male barista in a grey apron holding a coffee cup, standing straight, facing the camera, whole body from head to shoes visible, one person only.', CUT),
 "cut_p03": ('Full-body photo of a young woman student with a backpack looking at her phone, standing straight, facing the camera, whole body from head to shoes visible, one person only.', CUT),
 "cut_p04": ('Full-body photo of a bearded man in a navy jacket with crossed arms, standing straight, facing the camera, whole body from head to shoes visible, one person only.', CUT),
 "cut_p05": ("Full-body photo of a woman in a white doctor's coat holding a clipboard, standing straight, facing the camera, whole body from head to shoes visible, one person only.", CUT),
 "cut_p06": ('Full-body photo of a man in a denim shirt with a camera around his neck, standing straight, facing the camera, whole body from head to shoes visible, one person only.', CUT),
 "cut_p07": ('Full-body photo of a woman in a black blazer holding a laptop under her arm, standing straight, facing the camera, whole body from head to shoes visible, one person only.', CUT),
 "cut_p08": ('Full-body photo of a male florist in a dark green apron holding a small plant, standing straight, facing the camera, whole body from head to shoes visible, one person only.', CUT),
 "cut_p09": ('Full-body photo of a young man in a red cycling jacket holding a helmet, standing straight, facing the camera, whole body from head to shoes visible, one person only.', CUT),
 "cut_p10": ('Full-body photo of a middle-aged woman in a blue raincoat holding an umbrella, standing straight, facing the camera, whole body from head to shoes visible, one person only.', CUT),
 "cut_p11": ('Full-body photo of a woman chef in a white jacket with a towel on her shoulder, standing straight, facing the camera, whole body from head to shoes visible, one person only.', CUT),
 "doubt": ('Blue early dawn before sunrise. Seen from behind and slightly to the side, a young man with curly dark hair in a plain grey sweatshirt sits back in his chair away from the laptop at the desk, one hand rubbing the back of his neck, head tilted down towards the window, face not visible, a small warm desk lamp is the only light on. The room: small modern apartment, pale oak desk directly under one big window on the left, soft window daylight from the left, white wall, two green potted plants on the sill, one matte black mug, one plain silver laptop with no logo.', PHO),
 "desk": ("Over-the-shoulder view from behind of a young man in a plain grey sweatshirt working alone on a laptop at a wooden desk by a big window, small modern apartment, early morning, plants, a mug.", PHO),
}
MOTION = {"desk": "He types steadily on the laptop, his shoulders and hands move, leaves sway gently by the window. Slow push in.", "doubt": "He slowly rubs the back of his neck, breathes out, his shoulders sink. The lamp glows steadily. Very slow push in."}
json.dump({k: [a + b, MOTION.get(k, "")] for k, (a, b) in S.items()}, open(W + "/jobs.json", "w"))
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
DEPTH = r'''
import glob, torch
from PIL import Image
from transformers import pipeline
p = pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf", device=0)
for f in sorted(glob.glob("/kaggle/working/out/*_21.png")):
    if "cut_" in f: continue
    p(Image.open(f).convert("RGB"))["depth"].save(f.replace("_21.png", "_depth.png")); print("depth", f, flush=True)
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
mode=sys.argv[1]; end=float(sys.argv[2]); only=sys.argv[3]; R="Wan-AI/Wan2.2-TI2V-5B-Diffusers"; E=torch.load("/kaggle/working/emb.pt"); J=json.load(open("/kaggle/working/jobs.json")); O="/kaggle/working/out/"
src=("FastVideo/FastWan2.2-TI2V-5B-FullAttn-Diffusers" if mode=="fast" else R)
tr=WanTransformer3DModel.from_pretrained(src,subfolder="transformer",torch_dtype=torch.float16,low_cpu_mem_usage=True); vae=AutoencoderKLWan.from_pretrained(R,subfolder="vae",torch_dtype=torch.float32)
p=WanImageToVideoPipeline.from_pretrained(R,transformer=tr,vae=vae,text_encoder=None,tokenizer=None,image_encoder=None,image_processor=None,torch_dtype=torch.float16)
p.scheduler=UniPCMultistepScheduler.from_config(p.scheduler.config,flow_shift=5.0 if mode=="full" else 8.0); p.vae.to("cuda"); p.vae.enable_tiling(); log=[]
p.transformer.enable_group_offload(onload_device=torch.device("cuda"),offload_device=torch.device("cpu"),offload_type="block_level",num_blocks_per_group=2)  # 10 GB of weights don't fit beside the picture: stream them
LADDER=[(704,1280,81),(704,1280,49),(544,960,81)]; rung=0
kw=dict(num_inference_steps=16,guidance_scale=5.0) if mode=="full" else dict(num_inference_steps=4,guidance_scale=1.0)
todo=[(k,s) for s in (21,) for k in J]+([(k,22) for k in J] if mode=="fast" else [])
todo=[(only,21)]; import gc; gc.collect(); print("LOADED",flush=True)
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
    import gc; gc.collect(); torch.cuda.empty_cache(); json.dump(log,open(f"{O}log_{only}.json","w"))
'''
for n, c in (("paint", PAINT), ("depth", DEPTH), ("emb", EMB), ("move", MOVE)): open(f"{W}/{n}.py", "w").write(c)
env = lambda g: dict(os.environ, CUDA_VISIBLE_DEVICES=str(g), HF_HUB_DISABLE_PROGRESS_BARS="1", PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True")
ps = [subprocess.Popen([sys.executable, W + "/paint.py", str(g)], env=env(g)) for g in (0, 1)]; [p.wait() for p in ps]; print("stills", round(time.time() - T0), flush=True)
subprocess.run([sys.executable, W + "/depth.py"], env=env(0)); print("depth", round(time.time() - T0), flush=True)
J = json.load(open(W + "/jobs.json")); json.dump({k: J[k] for k in MOTION}, open(W + "/jobs.json", "w")); subprocess.run([sys.executable, W + "/emb.py"], env=env(0)); os.system("free -g; df -h /kaggle/working | tail -1")
def go(g, k): return subprocess.Popen([sys.executable, "-u", W + "/move.py", "full", str(T0 + 9999), k], env=env(g), stdout=open(f"{OUT}/move_{k}.txt", "w"), stderr=subprocess.STDOUT)
def ready(p, k, sec=1500):  # wait until this one has its model loaded, so two never load at once
    t = time.time()
    while p.poll() is None and time.time() - t < sec:
        if "LOADED" in open(f"{OUT}/move_{k}.txt").read(): return
        time.sleep(10)
a = go(0, "doubt"); ready(a, "doubt"); os.system("free -g"); b = go(1, "desk"); a.wait(); b.wait(); print("codes", a.returncode, b.returncode)
for k, p in (("doubt", a), ("desk", b)):
    if p.returncode: print("again", k, flush=True); q = go(0, k); q.wait(); print("code", q.returncode)
os.system(f"tail -n 6 {OUT}/move_*.txt; rm -f {W}/emb.pt; ls -la {OUT}"); print("all", round(time.time() - T0))
