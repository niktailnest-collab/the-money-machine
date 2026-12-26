"""Money & Machines - the studio's own brain and eyes on Kaggle's free GPUs: no daily limit on questions. Runs ON Kaggle.

One open model that reads, thinks and sees: Qwen3.8 27B (Apache-2.0, 4 bit, about 17 GB over the two T4 cards) in Ollama (MIT).
The judge of a script is another family: Gemma 4 31B. The workflow fills EPISODE and ONLY_LINES (the tasks, comma separated):
  exam    studio/exam.py: does it find the mistakes a person found?          -> out/skills_exam.json
  write   studio/doc_write.py for EPISODE                                    -> out/episode/*
  judge   studio/exam.py judge, once with each of the two models: which of them can tell a good script from a weak one? -> out/judge_<n>.log
  watch   studio/watch.py: every shot of the film (ONLY_SHOTS = its release) -> out/watch.json
"""
import json
import os
import shutil
import subprocess
import time
import urllib.request

EPISODE = None  # filled in by the workflow
ONLY_LINES = ""
ONLY_SHOTS = ""
W = "/kaggle/working"
OUT = f"{W}/out"
R = "/tmp/repo"
BRAIN = ["qwen3.8:27b", "hf.co/unsloth/Qwen3.8-27B-GGUF:UD-Q4_K_M"]
JUDGE = "gemma4:31b"
REPO = "https://github.com/niktailnest-collab/the-money-machine"


def sh(cmd, **k):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, **k)
    if r.returncode:
        print(cmd[:140], "->", r.returncode, (r.stdout + r.stderr)[-900:], flush=True)
    return r


def ask(model, body):
    q = dict(model=model, stream=False, think=False, options=dict(num_ctx=8192, num_predict=200), **body)
    r = urllib.request.Request("http://127.0.0.1:11434/api/chat", json.dumps(q).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=1800))


def run(cmd, env, log, hours):
    with open(f"{OUT}/{log}", "w") as f:
        try:
            rc = subprocess.run(cmd, shell=True, cwd=R, env=env, stdout=f, stderr=subprocess.STDOUT, timeout=hours * 3600).returncode
        except subprocess.TimeoutExpired:
            rc = "stopped after its time"
    print(f"== {cmd[:90]} -> {rc}\n" + open(f"{OUT}/{log}").read()[-5000:], flush=True)
    return rc


def best_judge(env, brain, done):
    """The judge has to prove himself first: two finished scripts, one good and one weak (studio/exam.py judge)."""
    gap = {}
    for n, m in enumerate((JUDGE, brain), 1):
        run("python studio/exam.py judge", dict(env, LOCAL_LLM_JUDGE=m), f"judge_{n}.log", 1)
        try:
            r = json.load(open(f"{R}/data/skills_exam.json"))["judge"]
            shutil.copy(f"{R}/data/skills_exam.json", f"{OUT}/judge_{n}.json")
            if any(m in b for b in r.get("by", [])):
                gap[m] = round(r["good"] - r["weak"], 1)
                done[f"judge {m}"] = f"good {r['good']}, weak {r['weak']}"
        except (OSError, KeyError, ValueError):
            pass
        if gap.get(m, 0) >= 1.5:
            break
    m = max(gap, key=gap.get) if gap else JUDGE
    print(f"== the judge is {m} {gap}", flush=True)
    return m


def main():
    os.makedirs(OUT, exist_ok=True)
    t0 = time.time()
    done = {}
    sh("apt-get update -qq && apt-get install -y -qq zstd ffmpeg")
    sh("curl -fsSL https://ollama.com/install.sh | sh")
    os.makedirs("/tmp/models", exist_ok=True)
    subprocess.Popen("OLLAMA_MODELS=/tmp/models OLLAMA_HOST=127.0.0.1:11434 OLLAMA_KEEP_ALIVE=90m OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_NUM_PARALLEL=1 "
                     "OLLAMA_FLASH_ATTENTION=1 ollama serve", shell=True, stdout=open(f"{OUT}/ollama.log", "w"), stderr=subprocess.STDOUT)
    time.sleep(8)
    tasks = [t for t in ONLY_LINES.split(",") if t]
    brain = None
    for m in BRAIN:
        if sh(f"ollama pull {m}", timeout=3000).returncode == 0:
            try:
                a = ask(m, dict(messages=[dict(role="user", content="Say: ready")]))
                print(m, a["message"]["content"][:80], f"{a.get('eval_count', 0) / max(1e-9, a.get('eval_duration', 1) / 1e9):.1f} words' pieces a second", flush=True)
                brain = m
                break
            except Exception as e:  # noqa: BLE001
                print(m, "does not run:", type(e).__name__, str(e)[:200], flush=True)
    if not brain:
        raise SystemExit("no brain could be loaded")
    if {"write", "judge"} & set(tasks):
        sh(f"ollama pull {JUDGE}", timeout=3000)
    print(sh("nvidia-smi --query-gpu=memory.used,memory.total --format=csv; ollama ps; df -h /tmp /kaggle/working").stdout, flush=True)
    done["ready_after"] = round(time.time() - t0)
    sh(f"rm -rf {R} && git clone -q --depth 1 {REPO} {R}")
    env = dict(os.environ, LOCAL_LLM_URL="http://127.0.0.1:11434", LOCAL_LLM_MODEL=brain, LOCAL_LLM_EYES=brain, LOCAL_LLM_JUDGE=JUDGE if "write" in tasks else brain,
               LOCAL_LLM_THINK="1", LOCAL_LLM_CTX="24576", PYTHONPATH=R)
    for t in tasks:
        t1 = time.time()
        if t == "exam":
            for part in ("eyes", "source"):
                done[f"exam {part}"] = run(f"python studio/exam.py {part}", env, f"exam_{part}.log", 3)
            shutil.copy(f"{R}/data/skills_exam.json", f"{OUT}/skills_exam.json")
        elif t == "judge":
            best_judge(env, brain, done)
        elif t == "write":
            env["LOCAL_LLM_JUDGE"] = best_judge(env, brain, done)  # (a judge who can't tell good from bad would let anything through)
            done["write"] = run(f"python studio/doc_write.py {EPISODE}", env, "write.log", 7 if "exam" in tasks else 9.8)
            os.makedirs(f"{OUT}/episode", exist_ok=True)
            for f in ("doc.json", "storyboard.json", "script.md", "doc_log.json", "doc_progress.json", "audit.json", "audit_short.json"):
                p = f"{R}/episodes/{EPISODE}/{f}"
                if os.path.exists(p) and os.path.getmtime(p) > t1:  # (only what was written now: an old script never comes back as a new one)
                    shutil.copy(p, f"{OUT}/episode/{f}")
            if os.path.exists(f"{R}/data/craft.json"):  # (what it learned while writing)
                shutil.copy(f"{R}/data/craft.json", f"{OUT}/episode/craft.json")
        elif t == "watch":
            res = {}
            film = json.load(open(f"{R}/episodes/{EPISODE}/storyboard.json"))["film"]
            for which, name in (("film", f"{film}.mp4"), ("short", f"{film}_trailer_short.mp4")):
                urllib.request.urlretrieve(f"{REPO}/releases/download/{ONLY_SHOTS}/{name}", f"/tmp/{name}")
                run(f"python studio/watch.py {EPISODE} {which} /tmp/{name} /tmp/{which}.json", env, f"watch_{which}.log", 3)
                if os.path.exists(f"/tmp/{which}.json"):
                    res[which] = json.load(open(f"/tmp/{which}.json"))
            json.dump(res, open(f"{OUT}/watch.json", "w"), indent=1, ensure_ascii=False)
        done[f"{t} seconds"] = round(time.time() - t1)
        json.dump(dict(done, brain=brain), open(f"{OUT}/stats.json", "w"), indent=1)


if __name__ == "__main__":
    main()
