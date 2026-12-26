"""Money & Machines - the pictures of one documentary film. Runs ON Kaggle's two free GPUs.

Reads episodes/<slug>/jobs.json (studio/doc_plan.py) and makes everything that isn't made yet:
  out/scenes/<id>.png + _depth.png   AI scenes (Z-Image Turbo, Apache-2.0), each looked at by an open vision AI and painted again
                                     when hands, faces or stray writing are wrong (up to 3 tries); depth for camera moves
  out/desk/<id>.mp4 | .png           the desk room (Blender Cycles, identity/desk.py)
  out/moves/<id>.mp4                 the few scenes that really move (Wan 2.2 5B, Apache-2.0), as many as time allows
  out/music/<cue>.wav                the film's one score in three moods (ACE-Step 1.5, MIT)
  out/report.json                    what was made, how long it took, what stayed imperfect
Pictures from earlier runs of the same film (releases kaggle-doc-<slug>-N) are never made twice.
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile

EPISODE = None  # filled in by the workflow
ONLY_LINES = ""  # "" = everything | "still" = no moving scenes (quick)
ONLY_SHOTS = ""
REPO = "niktailnest-collab/the-money-machine"
BRANCH = "main"
T0, W = time.time(), "/kaggle/working"
OUT, RP, TMP = f"{W}/out", "/tmp/repo", "/tmp/mm"
STOP_MOVES = 9.6 * 3600    # no new moving scene starts after this (Kaggle ends a session at 12 h)
REPORT = {"made": {}, "sec": {}, "flawed": {}, "missing": []}


def sh(c, check=False):
    return subprocess.run(c, shell=True, check=check)


def mark(k):
    REPORT["sec"][k] = round(time.time() - T0)
    json.dump(REPORT, open(f"{OUT}/report.json", "w"), indent=1)
    print(f"== {k}: {REPORT['sec'][k]} s", flush=True)


def env(g, **k):
    return dict(os.environ, CUDA_VISIBLE_DEVICES=str(g), HF_HUB_DISABLE_PROGRESS_BARS="1", PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True", **k)


def lighten(keep=""):
    """Models that are done are deleted: four big ones in a row overflowed the disk, the machine locked it, and no scene
    of the Base44 film moved (25 Dec 2026)."""
    hub = os.path.expanduser("~/.cache/huggingface/hub")
    for d in os.listdir(hub) if os.path.isdir(hub) else []:
        if d.startswith("models--") and not (keep and keep in d):
            shutil.rmtree(f"{hub}/{d}", ignore_errors=True)
    sh("rm -rf /tmp/ace /tmp/music /root/.cache/uv /tmp/f /tmp/e.zip /tmp/a.zip; df -h / /tmp | cat")


def both(script, *args, log):
    """The same worker on both GPUs, each taking every other item."""
    ps = [subprocess.Popen([sys.executable, "-u", f"{TMP}/{script}.py", str(g), *map(str, args)], env=env(g, LOCAL_VL="1"),
                           stdout=open(f"{OUT}/log_{log}_{g}.txt", "a"), stderr=subprocess.STDOUT) for g in (0, 1)]
    r = [p.wait() for p in ps]
    if any(r):
        sh(f"tail -n 12 {OUT}/log_{log}_*.txt")
    return r


PAINT = r'''
import torch, json, sys, os
from diffusers import DiffusionPipeline
from diffusers.quantizers import PipelineQuantizationConfig
g=int(sys.argv[1]); J=json.load(open("/tmp/mm/todo.json")); O="/tmp/mm/takes/"; os.makedirs(O,exist_ok=True)
q=PipelineQuantizationConfig(quant_backend="bitsandbytes_4bit",quant_kwargs={"load_in_4bit":True,"bnb_4bit_quant_type":"nf4","bnb_4bit_compute_dtype":torch.float32},components_to_quantize=["transformer","text_encoder"])
p=DiffusionPipeline.from_pretrained("Tongyi-MAI/Z-Image-Turbo",torch_dtype=torch.float32,quantization_config=q).to("cuda"); p.set_progress_bar_config(disable=True)
for i,(k,prompt,tall,seed) in enumerate(J):
    f=f"{O}{k}_{seed}.png"
    if i%2!=g or os.path.exists(f): continue
    w,h=(704,1280) if tall else (1280,704)
    p(prompt=prompt,width=w,height=h,num_inference_steps=9,guidance_scale=0.0,generator=torch.Generator("cuda").manual_seed(seed)).images[0].save(f); print("painted",k,seed,flush=True)
'''
LOOK = r'''
import json, sys, os
sys.path.insert(0,"/tmp/repo")
from studio import ai
g=int(sys.argv[1]); J=json.load(open("/tmp/mm/look.json")); R={}
Q="""This photograph is for a documentary. Wanted: "{what}". People wanted: {who}. Look very carefully at hands, arms, faces, screens and signs. Answer in JSON:
{{"match": 0-10 (how well it shows what is wanted),
 "body_wrong": true/false (extra or missing fingers, a third arm or hand, fused or twisted limbs, a deformed face),
 "writing": true/false (large readable words, gibberish letters or a company logo),
 "face": true/false (a person's face is clearly visible from the front),
 "people": number of people, "looks_real": 0-10, "what": "one short sentence on the worst problem, or empty"}}"""
for i,(k,f,what,who,close) in enumerate(J):
    if i%2!=g: continue
    try:
        r=ai.generate(Q.format(what=what,who={"founder":"one man or woman seen from behind or the side","nobody":"none, an empty place"}.get(who,who)),want_json=True,images=[open(f,"rb").read()],max_tokens=300,retries=1)
        bad=[]; m=float(r.get("match") or 0)
        if r.get("body_wrong"): bad.append("body")
        if r.get("writing"): bad.append("writing")
        if who=="founder" and r.get("face") and not close: bad.append("face")
        if who=="nobody" and int(r.get("people") or 0)>0: bad.append("a person")
        if m<6: bad.append("not what was asked")
        R[f]=dict(score=round(m+float(r.get("looks_real") or 0)-6*len(bad),1),bad=bad,what=str(r.get("what") or "")[:160])
    except Exception as e: R[f]=dict(score=5,bad=[],what=f"not judged: {type(e).__name__}")
    print(k,R[f],flush=True); json.dump(R,open(f"/tmp/mm/seen_{g}.json","w"))
'''
DEPTH = r'''
import glob, os, torch
from PIL import Image
from transformers import pipeline
p=pipeline("depth-estimation",model="depth-anything/Depth-Anything-V2-Small-hf",device=0)
for f in sorted(glob.glob("/kaggle/working/out/scenes/*.png")):
    o=f[:-4]+"_depth.png"
    if "_depth" in f or os.path.exists(o): continue
    p(Image.open(f).convert("RGB"))["depth"].save(o)
'''
EMB = r'''
import torch, json
from transformers import AutoTokenizer, UMT5EncoderModel, BitsAndBytesConfig
R="Wan-AI/Wan2.2-TI2V-5B-Diffusers"; J=json.load(open("/tmp/mm/moves.json"))
t=AutoTokenizer.from_pretrained(R,subfolder="tokenizer"); m=UMT5EncoderModel.from_pretrained(R,subfolder="text_encoder",quantization_config=BitsAndBytesConfig(load_in_8bit=True),device_map={"":0})
NEG="cartoon, painting, 3d render, overexposed, static, blurry details, subtitles, text, logo, watermark, extra fingers, deformed hands, deformed face, extra limbs, fused fingers, morphing, flicker"
def e(x):
    k=t([x],padding="max_length",max_length=512,truncation=True,return_tensors="pt").to("cuda")
    with torch.no_grad(): h=m(k.input_ids,k.attention_mask).last_hidden_state.float()
    n=int(k.attention_mask.sum()); h[:,n:]=0; return h.cpu()
torch.save(dict(neg=e(NEG),**{j["id"]:e(j["motion"].rstrip(".")+". Very slow push in. "+j["prompt"][:420]) for j in J}),"/tmp/mm/emb.pt"); print("prompts encoded")
'''
MOVE = r'''
import torch, json, sys, time, os, gc, fcntl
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
end=float(sys.argv[2]); R="Wan-AI/Wan2.2-TI2V-5B-Diffusers"; E=torch.load("/tmp/mm/emb.pt"); J=json.load(open("/tmp/mm/moves.json")); O="/kaggle/working/out/moves/"
tr=WanTransformer3DModel.from_pretrained(R,subfolder="transformer",torch_dtype=torch.float16,low_cpu_mem_usage=True); vae=AutoencoderKLWan.from_pretrained(R,subfolder="vae",torch_dtype=torch.float32)
p=WanImageToVideoPipeline.from_pretrained(R,transformer=tr,vae=vae,text_encoder=None,tokenizer=None,image_encoder=None,image_processor=None,torch_dtype=torch.float16)
p.scheduler=UniPCMultistepScheduler.from_config(p.scheduler.config,flow_shift=5.0); p.vae.to("cuda"); p.vae.enable_tiling()
p.transformer.enable_group_offload(onload_device=torch.device("cuda"),offload_device=torch.device("cpu"),offload_type="block_level",num_blocks_per_group=2)
gc.collect(); print("LOADED",flush=True); took=2700
def claim():
    """The next clip nobody has started (both GPUs share one list)."""
    with open("/tmp/mm/claims.txt","a+") as f:
        fcntl.flock(f,fcntl.LOCK_EX); f.seek(0); done=f.read().split()
        k=next((j for j in J if j["id"] not in done),None)
        if k: f.write(k["id"]+"\n")
        return k
while time.time()+took*1.1<end:
    j=claim()
    if not j: break
    t=time.time(); size=[(704,1280,81),(704,1280,49),(544,960,81)]
    for h,w,n in size:
        try:
            im=Image.open(f"/kaggle/working/out/scenes/{j['id']}.png").convert("RGB").resize((w,h)); torch.cuda.reset_peak_memory_stats()
            fr=p(image=im,prompt_embeds=E[j["id"]].to("cuda",torch.float16),negative_prompt_embeds=E["neg"].to("cuda",torch.float16),height=h,width=w,num_frames=n,num_inference_steps=16,guidance_scale=5.0,generator=torch.Generator("cpu").manual_seed(21)).frames[0]
            export_to_video(fr,O+j["id"]+"_.mp4",fps=24,quality=9); os.replace(O+j["id"]+"_.mp4",O+j["id"]+".mp4"); took=max(600,time.time()-t); print("moved",j["id"],w,h,n,round(took),"s",flush=True); break
        except Exception as e:
            print("FAIL",j["id"],w,h,n,str(e)[:200],flush=True); gc.collect(); torch.cuda.empty_cache()
    gc.collect(); torch.cuda.empty_cache()
'''


def fetch(url, dest):
    urllib.request.urlretrieve(url, dest)
    return dest


def earlier(slug):
    """Everything earlier runs of this film already made."""
    try:
        rel = json.load(urllib.request.urlopen(f"https://api.github.com/repos/{REPO}/releases?per_page=100", timeout=60))
    except Exception as e:
        print("earlier runs unknown:", e, flush=True)
        return
    tags = [r["tag_name"] for r in rel if r["tag_name"].rpartition("-")[0] == f"kaggle-doc-{slug}"]
    for t in sorted(tags, key=lambda t: int(t.rpartition("-")[2])):
        try:
            z = zipfile.ZipFile(fetch(f"https://github.com/{REPO}/releases/download/{t}/outputs.zip", "/tmp/e.zip"))
            for n in z.namelist():
                if n.startswith("out/") and n.split("/")[1] in ("scenes", "desk", "moves", "music") and not n.endswith("/"):
                    os.makedirs(os.path.dirname(f"{TMP}/had/{n[4:]}"), exist_ok=True)
                    open(f"{TMP}/had/{n[4:]}", "wb").write(z.read(n))
            print("earlier run:", t, len(z.namelist()), "files", flush=True)
        except Exception as e:
            print("earlier run", t, "unreadable:", e, flush=True)


def had(path):
    return os.path.exists(f"{TMP}/had/{path}")


def scenes(J):
    todo = [j for j in J if j["type"] == "scene" and not had(f"scenes/{j['id']}.png")]
    best = {}
    for k in range(3):
        left = [j for j in todo if j["id"] not in best or best[j["id"]]["bad"]]
        if not left:
            break
        json.dump([[j["id"], j["prompt"], j["tall"], 21 + 100 * k + j.get("seed", 0)] for j in left], open(f"{TMP}/todo.json", "w"))
        both("paint", log="paint")
        mark(f"painted {k + 1}")
        look = [[j["id"], f"{TMP}/takes/{j['id']}_{21 + 100 * k + j.get('seed', 0)}.png", j["what"], j["who"], j["close"]] for j in left]
        json.dump([x for x in look if os.path.exists(x[1])], open(f"{TMP}/look.json", "w"))
        both("look", log="look")
        seen = {}
        for g in (0, 1):
            if os.path.exists(f"{TMP}/seen_{g}.json"):
                seen.update(json.load(open(f"{TMP}/seen_{g}.json")))
                os.remove(f"{TMP}/seen_{g}.json")
        for i, f, *_ in look:
            if os.path.exists(f):
                s = seen.get(f, dict(score=5, bad=[], what="not judged"))
                if i not in best or s["score"] > best[i]["score"]:
                    best[i] = dict(s, file=f)
        mark(f"looked {k + 1}")
    for i, b in best.items():
        shutil.copy(b["file"], f"{OUT}/scenes/{i}.png")
        if b["bad"]:
            REPORT["flawed"][i] = b["bad"] + [b["what"]]
    subprocess.run([sys.executable, f"{TMP}/depth.py"], env=env(0))
    mark("depth")
    lighten()


def desk(J, home):
    pages = json.load(open(f"{TMP}/assets/pages/pages.json")) if os.path.exists(f"{TMP}/assets/pages/pages.json") else {}
    img = lambda k: f"{TMP}/assets/pages/{k}.png"  # noqa: E731
    base = img(home) if os.path.exists(img(home)) else f"{RP}/identity/room/screen.png"
    plate = next((f"{OUT}/scenes/{j['id']}.png" for j in J if j.get("plate") and os.path.exists(f"{OUT}/scenes/{j['id']}.png")), "")
    for j in [j for j in J if j["type"] == "desk"]:
        ext = "png" if j["still"] else "mp4"
        if had(f"desk/{j['id']}.{ext}"):
            continue
        t = time.time()
        p = dict(j["params"], img=base, **({"plate": plate} if plate else {}))
        if j["shot"] == "page":
            k = p.pop("page")
            p.update(img=img(k) if os.path.exists(img(k)) else base, box=(pages.get(k) or {}).get("box") or [.2, .25, .6, .3])
        json.dump(p, open(f"{TMP}/p.json", "w"))
        w, h = (1080, 1920) if j["tall"] else (1920, 1080) if j["still"] else (1600, 900)
        f = f"/tmp/f/{j['id']}"
        fr = f"--f {round(j['len'] * .8)}:{round(j['len'] * .8)}" if j["still"] else ""
        cmd = [sys.executable, f"{RP}/identity/desk.py", j["shot"], f, "--room", f"{RP}/identity/room", "--gpu", "--spp", "150" if j["still"] else "64",
               "--w", str(w), "--h", str(h), "--len", str(j["len"]), "--time", j["time"], "--params", f"@{TMP}/p.json", *fr.split()]
        for again in range(2):  # (a frame lost to a hiccup is made on the second go: frames already there are skipped)
            ps = [subprocess.Popen(cmd + ["--part", f"{g}/{1 if j['still'] else 2}"], env=env(g), stdout=open(f"/tmp/desk{g}.log", "w"), stderr=subprocess.STDOUT)
                  for g in ((0,) if j["still"] else (0, 1))]
            [q.wait() for q in ps]
            n = len(os.listdir(f)) if os.path.isdir(f) else 0
            if n >= (1 if j["still"] else j["len"]):
                break
        else:
            sh("tail -15 /tmp/desk0.log")
            REPORT["missing"].append(j["id"])
            continue
        if j["still"]:
            fn = sorted(os.listdir(f))[0]
            sh(f"ffmpeg -v error -y -i {f}/{fn} {OUT}/desk/{j['id']}.png")
        else:
            sh(f"ffmpeg -v error -y -framerate 24 -i {f}/%04d.jpg -c:v libx264 -crf 12 -preset medium -pix_fmt yuv420p -g 12 {OUT}/desk/{j['id']}.mp4")
        shutil.rmtree(f, ignore_errors=True)
        REPORT["made"][j["id"]] = [j["shot"], j["len"], round(time.time() - t)]
        print(j["id"], j["shot"], j["len"], "frames", round(time.time() - t), "s", flush=True)
    mark("desk")


def music(m, slug):
    if all(had(f"music/{c}.wav") for c in m["cues"]):
        return
    src = open(f"{RP}/kaggle/film/run.py").read()  # the studio's own music maker (ACE-Step 1.5) is written there
    maker = src.split("MUSIC_SCRIPT = r'''")[1].split("'''")[0]
    style = "modern documentary underscore, felt piano, warm analog pad, soft round bass, the same small group of instruments throughout"
    jobs = {c: (f"{style}, {t}, instrumental, no vocals, no drums fills, leaves room for a narrator", 150, m["seed"], f"/tmp/music/{c}") for c, t in m["cues"].items()}
    json.dump(jobs, open("/tmp/music_jobs.json", "w"))
    open("/tmp/music_gen.py", "w").write(maker)
    sh("git clone -q --depth 1 https://github.com/ACE-Step/ACE-Step-1.5.git /tmp/ace && cd /tmp/ace && pip install -q uv && uv sync -q 2>&1 | tail -3")
    subprocess.run("cd /tmp/ace && uv run python /tmp/music_gen.py /tmp/music_jobs.json", shell=True, env=dict(os.environ, CUDA_VISIBLE_DEVICES="0"), timeout=2400)
    for c in jobs:
        w = [f for f in sorted(os.listdir(f"/tmp/music/{c}")) if f.endswith(".wav")] if os.path.isdir(f"/tmp/music/{c}") else []
        if w:
            shutil.copy(f"/tmp/music/{c}/{w[0]}", f"{OUT}/music/{c}.wav")
    mark("music")


def moves(J):
    todo = sorted([j for j in J if j.get("animate") and not had(f"moves/{j['id']}.mp4")], key=lambda j: j["animate"])
    for j in todo:
        if not os.path.exists(f"{OUT}/scenes/{j['id']}.png") and had(f"scenes/{j['id']}.png"):
            shutil.copy(f"{TMP}/had/scenes/{j['id']}.png", f"{OUT}/scenes/{j['id']}.png")
    todo = [j for j in todo if os.path.exists(f"{OUT}/scenes/{j['id']}.png") and "body" not in REPORT["flawed"].get(j["id"], [])]
    if not todo or time.time() - T0 > STOP_MOVES - 3000:
        return
    lighten(keep="Wan-AI")
    json.dump(todo, open(f"{TMP}/moves.json", "w"))
    subprocess.run([sys.executable, f"{TMP}/emb.py"], env=env(0))
    ps = []
    for g in (0, 1):  # one after the other: two of them loading at once don't fit in memory
        log = f"{OUT}/log_move_{g}.txt"
        ps.append(subprocess.Popen([sys.executable, "-u", f"{TMP}/move.py", str(g), str(T0 + STOP_MOVES + 3000)], env=env(g), stdout=open(log, "w"), stderr=subprocess.STDOUT))
        t = time.time()
        while ps[-1].poll() is None and time.time() - t < 1500 and "LOADED" not in open(log).read():
            time.sleep(10)
    [p.wait() for p in ps]
    sh(f"tail -n 4 {OUT}/log_move_*.txt")
    n = sum(os.path.exists(f"{OUT}/moves/{j['id']}.mp4") for j in todo)
    if not n:
        REPORT["missing"].append(f"moves: none of {len(todo)} could be made")
    mark("moves")


def main():
    for d in ("scenes", "desk", "moves", "music"):
        os.makedirs(f"{OUT}/{d}", exist_ok=True)
    os.makedirs(f"{TMP}/assets", exist_ok=True)
    sh(f"rm -rf {RP}; git clone -q --depth 1 -b {BRANCH} https://github.com/{REPO} {RP}", check=True)
    P = json.load(open(f"{RP}/episodes/{EPISODE}/jobs.json"))
    for n, c in (("paint", PAINT), ("look", LOOK), ("depth", DEPTH), ("emb", EMB), ("move", MOVE)):
        open(f"{TMP}/{n}.py", "w").write(c)
    if P.get("assets"):
        try:
            zipfile.ZipFile(fetch(f"https://github.com/{REPO}/releases/download/{P['assets']}/assets.zip", "/tmp/a.zip")).extractall(f"{TMP}/assets")
        except Exception as e:
            print("pages missing:", e, flush=True)
    earlier(EPISODE)
    sh("pip install -q -U 'diffusers>=0.35' 'transformers>=4.57' accelerate bitsandbytes ftfy imageio imageio-ffmpeg safetensors sentencepiece peft bpy opencv-python-headless 2>&1 | tail -2; nvidia-smi -L")
    mark("ready")
    J = P["jobs"]
    for name, f in (("scenes", lambda: scenes(J)), ("desk", lambda: desk(J, P["home"])), ("music", lambda: music(P["music"], EPISODE)),
                    ("moves", lambda: None if ONLY_LINES == "still" else moves(J))):
        try:
            f()
        except Exception as e:  # one part failing must not throw away the others: the cut says what is missing
            import traceback
            traceback.print_exc()
            REPORT["missing"].append(f"{name}: {type(e).__name__} {str(e)[:200]}")
    need = [j["id"] for j in J if j["type"] == "scene" and not (os.path.exists(f"{OUT}/scenes/{j['id']}.png") or had(f"scenes/{j['id']}.png"))]
    REPORT["missing"] += need
    mark("all")
    sh(f"find {OUT} -type f | wc -l; du -sh {OUT}; rm -rf {W}/repo")


main()
