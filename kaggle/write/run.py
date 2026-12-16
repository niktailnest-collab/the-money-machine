"""Money & Machines - script writer on Kaggle's free GPUs (no daily AI limit). Runs ON Kaggle.

Installs Ollama (MIT), pulls the writing models (Apache-2.0: Gemma 4 31B for writing, Qwen3 30B-A3B for the shot
layout - chosen in the 15 Dec 2026 test, archive/kaggle/llmbench), clones the repo and runs
    studio/screenwriter.py <EPISODE> --draft-only
The judge (a different model family, online) runs afterwards on GitHub (--judge-only). Outputs: out/storyboard.json,
out/writer_progress.json, out/writer_log.json, out/write.log.
"""
import os
import shutil
import subprocess
import time

EPISODE = None  # filled in by the workflow
ONLY_LINES = ""  # unused
ONLY_SHOTS = ""  # unused
W = "/kaggle/working"
OUT = f"{W}/out"
WRITER = "gemma4:31b"
FAST = "qwen3:30b-a3b"
REPO = "https://github.com/niktailnest-collab/the-money-machine"


def sh(cmd, **k):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, **k)
    if r.returncode:
        print(cmd[:120], "->", r.returncode, (r.stdout + r.stderr)[-800:], flush=True)
    return r


def main():
    os.makedirs(OUT, exist_ok=True)
    t0 = time.time()
    sh("apt-get update -qq && apt-get install -y -qq zstd")
    sh("curl -fsSL https://ollama.com/install.sh | sh")
    subprocess.Popen("OLLAMA_HOST=127.0.0.1:11434 OLLAMA_KEEP_ALIVE=60m OLLAMA_MAX_LOADED_MODELS=1 ollama serve",
                     shell=True, stdout=open(f"{OUT}/ollama.log", "w"), stderr=subprocess.STDOUT)
    time.sleep(8)
    for m in (WRITER, FAST):
        sh(f"ollama pull {m}", timeout=2400)
    print(f"models ready in {time.time() - t0:.0f}s", flush=True)
    sh(f"rm -rf {W}/repo && git clone -q --depth 1 {REPO} {W}/repo")
    env = dict(os.environ, LOCAL_LLM_URL="http://127.0.0.1:11434", LOCAL_LLM_MODEL=WRITER, LOCAL_LLM_FAST=FAST,
               LOCAL_LLM_CTX="16384", PYTHONPATH=f"{W}/repo")
    with open(f"{OUT}/write.log", "w") as log:
        p = subprocess.run(f"cd {W}/repo && python studio/screenwriter.py {EPISODE} --draft-only", shell=True, env=env,
                           stdout=log, stderr=subprocess.STDOUT, timeout=11 * 3600)
    print(open(f"{OUT}/write.log").read()[-6000:], flush=True)
    ep = f"{W}/repo/episodes/{EPISODE}"
    for f in ("storyboard.json", "writer_progress.json", "writer_log.json", "research.json"):
        if os.path.exists(f"{ep}/{f}"):
            shutil.copy(f"{ep}/{f}", f"{OUT}/{f}")
    open(f"{OUT}/rc.txt", "w").write(str(p.returncode))
    print(f"done in {time.time() - t0:.0f}s, rc {p.returncode}", flush=True)


if __name__ == "__main__":
    main()
