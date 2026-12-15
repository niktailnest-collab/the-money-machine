"""Money & Machines - which open writing model runs well on Kaggle's free 2x T4, and how well does it write?
Runs ON Kaggle. Installs Ollama (MIT), tries candidate open-weight models (Apache-2.0 licences), measures speed,
and has each write the same test scene, so the drafts can be compared before the script writer moves here.
Outputs: out/<model>.md (the scene), out/stats.json (load time, tokens/s, errors).
"""
import json
import os
import subprocess
import time
import urllib.request

EPISODE = None  # unused (the workflow fills it for every job)
ONLY_LINES = ""
ONLY_SHOTS = ""
W = "/kaggle/working"
OUT = f"{W}/out"
CANDIDATES = ["qwen3.8:27b", "gemma4:31b", "gemma4:26b", "qwen3:32b", "gemma3:27b", "qwen3:30b-a3b"]
API = "http://127.0.0.1:11434"

FACTS = """FACTS (fictional test founder, use only these):
- Mara Ortiz, 31, worked night shifts as a hospital billing clerk in Phoenix until March 2024.
- She spent 3 hours a night fixing rejected insurance claims by hand; about 1 in 6 claims came back rejected.
- In January 2024 she wrote a Python script with ChatGPT's help that read rejection codes and drafted fixes.
- The first version took 11 days of evenings; it broke on scanned PDFs, so she added Tesseract OCR.
- Her supervisor said: "If this works, I'll buy you lunch for a year." It cut her fix time from 3 hours to 40 minutes.
- In March 2024 she quit and launched ClaimPilot at $49 per clinic per month; 3 clinics signed up in the first month.
- In August 2024 a clinic's data was mislabeled by an OCR error and they cancelled; she lost $1,200 of yearly revenue
  and added a human-check step for every claim over $500.
- By October 2025: 140 clinics, $6,860 monthly revenue, still a team of two."""

TASK = """You are a screenwriter for a premium animated documentary. Write ONE scene (about 450-600 words) of the
film, as a screenplay: lines like "MARA: ..." / "NARRATOR: ..." / "DEV (her brother, sceptical): ...".
The scene: the night in January 2024 when Mara's script first works on real rejected claims, and her brother Dev, who
thinks she should not quit a safe job, asks exactly how it works and what it costs.
Rules: only the facts below (no invented numbers, names or results); show the process concretely (what the script
reads, what it drafts, what broke); every line shows a want, a fear or a decision; but/therefore causality; dialogue
sounds like real people, not a summary; narrator at most a quarter of the lines; no cliches ("game-changer",
"little did she know", "everything changed"); nothing addressed to the viewer; end on an unresolved "but".

""" + FACTS


def sh(cmd, **k):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, **k)


def post(path, body, timeout=3600):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def main():
    os.makedirs(OUT, exist_ok=True)
    stats = {"gpus": sh("nvidia-smi --query-gpu=name,memory.total --format=csv").stdout}
    t0 = time.time()
    sh("apt-get update -qq && apt-get install -y -qq zstd")  # the installer needs zstd
    r = sh("curl -fsSL https://ollama.com/install.sh | sh")
    stats["install_s"] = round(time.time() - t0)
    stats["install_tail"] = (r.stdout + r.stderr)[-600:]
    srv = subprocess.Popen("OLLAMA_HOST=127.0.0.1:11434 OLLAMA_KEEP_ALIVE=30m ollama serve",
                           shell=True, stdout=open(f"{OUT}/ollama.log", "w"), stderr=subprocess.STDOUT)
    time.sleep(8)
    for model in CANDIDATES:
        s = {}
        t1 = time.time()
        p = sh(f"ollama pull {model}", timeout=2400)
        s["pull_s"] = round(time.time() - t1)
        if p.returncode != 0:
            s["error"] = (p.stdout + p.stderr)[-300:]
            stats[model] = s
            json.dump(stats, open(f"{OUT}/stats.json", "w"), indent=1)
            continue
        try:
            t2 = time.time()
            res = post("/api/generate", {"model": model, "prompt": TASK, "stream": False,
                                         "options": {"num_ctx": 16384, "temperature": 0.8, "num_predict": 2500}})
            s["wall_s"] = round(time.time() - t2)
            s["load_s"] = round(res.get("load_duration", 0) / 1e9, 1)
            s["prompt_tok_s"] = round(res.get("prompt_eval_count", 0) / max(1e-9, res.get("prompt_eval_duration", 1) / 1e9), 1)
            s["gen_tokens"] = res.get("eval_count", 0)
            s["gen_tok_s"] = round(res.get("eval_count", 0) / max(1e-9, res.get("eval_duration", 1) / 1e9), 1)
            text = res.get("response", "")
            s["thinking_in_answer"] = "<think>" in text
            open(f"{OUT}/{model.replace(':', '_')}.md", "w").write(text)
            s["gpu_after"] = sh("nvidia-smi --query-gpu=memory.used --format=csv").stdout
        except Exception as e:
            s["error"] = f"{type(e).__name__} {e}"[:300]
        stats[model] = s
        json.dump(stats, open(f"{OUT}/stats.json", "w"), indent=1)
        sh(f"ollama rm {model}")  # free the disk for the next one
    srv.terminate()
    print(json.dumps(stats, indent=1), flush=True)


if __name__ == "__main__":
    main()
