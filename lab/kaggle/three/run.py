"""The desk room on Kaggle's two free GPUs. Shots to make are listed in lab/kaggle/three/shots; each GPU takes every other frame."""
import json, os, subprocess, sys, time
sh = lambda c: subprocess.run(c, shell=True, check=True); OUT = "/kaggle/working/out"; os.makedirs(OUT, exist_ok=True); R = "https://github.com/niktailnest-collab/the-money-machine"
sh(f"git clone -q --depth 1 -b documentary-engine {R} /tmp/repo; curl -sL -o /tmp/h.zip {R}/releases/download/lab-fetch-5/a.zip; mkdir -p /tmp/h; unzip -q -o /tmp/h.zip -d /tmp/h; cp -r /tmp/repo/lab/room /tmp/room; cp -r /tmp/h/out/h /tmp/room/h; pip install -q bpy opencv-python-headless 2>&1 | tail -1; nvidia-smi -L"); log = {}
for line in open("/tmp/repo/lab/kaggle/three/shots").read().split("\n"):
    if not line.strip(): continue
    shot, spp = line.split()[:2]; t = time.time(); ps = [subprocess.Popen([sys.executable, "/tmp/repo/lab/blender/desk.py", shot, f"/tmp/f/{shot}", "--room", "/tmp/room", "--gpu", "--spp", spp, "--part", f"{g}/2"], env=dict(os.environ, CUDA_VISIBLE_DEVICES=str(g)), stdout=open(f"/tmp/{shot}{g}.log", "w"), stderr=subprocess.STDOUT) for g in (0, 1)]; [p.wait() for p in ps]
    n = len(os.listdir(f"/tmp/f/{shot}")) if os.path.isdir(f"/tmp/f/{shot}") else 0; log[shot] = dict(frames=n, sec=round(time.time() - t)); print(shot, log[shot], flush=True); os.system(f"grep -h 'rendering on\\|Error\\|frame 5 \\|frame 6 ' /tmp/{shot}?.log | head -5")
    if not n: os.system(f"tail -25 /tmp/{shot}0.log"); break
    sh(f"ffmpeg -v error -y -framerate 24 -i /tmp/f/{shot}/%04d.jpg -c:v libx264 -crf 11 -preset slow -pix_fmt yuv420p -g 12 {OUT}/{shot}.mp4"); json.dump(log, open(OUT + "/three.json", "w"))
