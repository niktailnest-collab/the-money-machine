"""Path-traced 3D on Kaggle's free GPUs (Blender Cycles as a Python package). Two processes, one per GPU, each takes every other frame."""
import os, subprocess, sys, time, json
sh = lambda c: subprocess.run(c, shell=True, check=True); OUT = "/kaggle/working/out"; os.makedirs(OUT, exist_ok=True); T = time.time()
sh("git clone -q --depth 1 -b documentary-engine https://github.com/niktailnest-collab/the-money-machine /tmp/repo; pip install -q bpy 2>&1 | tail -1; nvidia-smi -L")
log = {}
for shot, spp in (("left", 110), ("serve", 90), ("pour", 90), ("count", 90), ("launch", 80)):
    t = time.time(); ps = [subprocess.Popen([sys.executable, "/tmp/repo/lab/blender/till.py", shot, f"/tmp/f/{shot}", "--gpu", "--spp", str(spp), "--part", f"{g}/2"], env=dict(os.environ, CUDA_VISIBLE_DEVICES=str(g)), stdout=open(f"/tmp/{shot}{g}.log", "w"), stderr=subprocess.STDOUT) for g in (0, 1)]; [p.wait() for p in ps]
    print(shot, round(time.time() - t), "s", flush=True); os.system(f"grep -h 'rendering on\\|Error\\|frame 4 \\|frame 5 ' /tmp/{shot}?.log | head -6"); n = len(os.listdir(f"/tmp/f/{shot}")) if os.path.isdir(f"/tmp/f/{shot}") else 0; log[shot] = dict(frames=n, sec=round(time.time() - t))
    if not n: os.system(f"tail -25 /tmp/{shot}0.log"); break
    if n: sh(f"ffmpeg -v error -y -framerate 24 -i /tmp/f/{shot}/%04d.jpg -c:v libx264 -crf 12 -preset slow -pix_fmt yuv420p -g 12 {OUT}/{shot}.mp4")
    json.dump(log, open(OUT + "/three.json", "w"))
print("all", round(time.time() - T), log)
