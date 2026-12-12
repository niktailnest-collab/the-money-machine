"""Test: judge an episode's already-painted takes with the GPU's own vision AI (dry run, compares with hand picks)."""
import os
import subprocess

EPISODE = None  # filled in by the workflow
ONLY_LINES = ""
ONLY_SHOTS = ""
TAG = "kaggle-ep2-22"
REPO = "https://github.com/niktailnest-collab/the-money-machine"


def sh(c):
    print("+", c[:150], flush=True)
    subprocess.run(c, shell=True)


def main():
    W, OUT = "/kaggle/working", "/kaggle/working/out"
    os.makedirs(OUT, exist_ok=True)
    sh("pip install -q -U bitsandbytes accelerate 'transformers>=4.57' mediapipe")
    sh(f"git clone -q --depth 1 {REPO} {W}/repo")
    sh(f"curl -sSL -o {W}/takes.zip {REPO}/releases/download/{TAG}/outputs.zip && cd {W} && unzip -q takes.zip -d takes")
    sh(f"curl -sSL -o {W}/face.task https://storage.googleapis.com/mediapipe-models/face_landmarker/"
       "face_landmarker/float16/1/face_landmarker.task")
    env = dict(os.environ, LOCAL_VL="1", PYTHONPATH=f"{W}/repo")
    subprocess.run(f"cd {W}/repo && python studio/picker.py {EPISODE} {W}/takes/out/shots {W}/face.task dry "
                   f"2>&1 | tee {OUT}/picker.log", shell=True, env=env)
    sh(f"cp {W}/repo/episodes/{EPISODE}/pick_ai.json {W}/repo/episodes/{EPISODE}/pick_report.md {OUT}/")
    sh(f"rm -rf {W}/repo {W}/takes {W}/takes.zip")


if __name__ == "__main__":
    main()
