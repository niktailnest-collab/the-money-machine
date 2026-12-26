"""Which free models can do which checking job today? Asks every candidate the same two small questions with known answers.
python studio/try_models.py          (workflow skills_exam.yml, "models")   prints one line per model
"""
import base64
import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import ai, audit  # noqa: E402

EYES = re.compile(r"vl|vision|omni|gemma-[34]|llama-4|pixtral|mistral-(small|medium|large)|kimi|qwen3\.[5-9]|minimax-m3|glm-.*v|phi-4-multi|nemotron-nano-12b|scout|maverick|magistral|ministral", re.I)
BRAINS = re.compile(r"gpt-oss-120b|kimi|minimax|nemotron.*(ultra|super)|deepseek|qwen3.*(max|235|397|next|122)|mistral-(large|medium)|glm-[45]|command-a|llama-4-maverick", re.I)
NOT = re.compile(r"embed|rerank|guard|safety|reward|parse|retriev|clip|detector|whisper|tts|ocr|transl|calibration|cosmos|gliner", re.I)


def places():
    e, out = os.environ, []
    for kind, url, base, key in (
            ("nvidia", "https://integrate.api.nvidia.com/v1/models", "https://integrate.api.nvidia.com/v1/chat/completions", e.get("NVIDIA_API_KEY")),
            ("mistral", "https://api.mistral.ai/v1/models", "https://api.mistral.ai/v1/chat/completions", e.get("MISTRAL_API_KEY")),
            ("groq", "https://api.groq.com/openai/v1/models", "https://api.groq.com/openai/v1/chat/completions", e.get("GROQ_API_KEY")),
            ("openrouter", "https://openrouter.ai/api/v1/models", "https://openrouter.ai/api/v1/chat/completions", e.get("OPENROUTER_API_KEY"))):
        if not key:
            continue
        try:
            names = [m["id"] for m in ai._get(url, {"Authorization": f"Bearer {key}"}).get("data", [])]
        except Exception as x:  # noqa: BLE001
            print(kind, "list failed", type(x).__name__, getattr(x, "code", ""), flush=True)
            continue
        if kind == "openrouter":
            names = [n for n in names if n.endswith(":free")]
        out.append((kind, base, key, [n for n in names if not NOT.search(n)]))
    tok, acc = ai._cf()
    if tok:
        try:
            r = ai._get(f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/models/search?per_page=200", {"Authorization": f"Bearer {tok}"})
            out.append(("cloudflare", f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/v1/chat/completions", tok,
                        [m["name"] for m in r.get("result", []) if "lora" not in m["name"] and not NOT.search(m["name"])]))
        except Exception as x:  # noqa: BLE001
            print("cloudflare list failed", type(x).__name__, getattr(x, "code", ""), flush=True)
    return out


def main():
    d = os.path.join(ROOT, "tests", "exams")
    pics = [open(os.path.join(d, "eyes", f), "rb").read() for f in ("040a.jpg", "061a.jpg")]
    s = json.load(open(os.path.join(d, "source_base44.json"), encoding="utf-8"))
    fx = {f["id"]: f for f in s["facts"]}
    ln = {x["id"]: x for x in s["lines"]}
    pick = [ln[i] for i in ("A02", "A03", "C01", "C02", "F02", "I07")]
    for kind, base, key, names in places():
        print(f"== {kind}: {len(names)} models: {', '.join(names)}"[:3000], flush=True)
        for n in names:
            if EYES.search(n):
                t = time.time()
                try:
                    a = ai._openai_style(base, key, n, 'Two pictures. Return JSON only: {"people_in_1": number, "people_in_2": number, "anything_cut_off_or_missing_in_2": "max 12 words", "text_in_2": "every word you can read"}', False, 1500, pics, temperature=0)
                    print(f"EYES {kind} {n} {time.time() - t:.0f}s {re.sub(chr(10), ' ', a)[-330:]}", flush=True)
                except Exception as x:  # noqa: BLE001
                    print(f"EYES {kind} {n} -- {type(x).__name__} {getattr(x, 'code', '')}", flush=True)
            if BRAINS.search(n):
                t = time.time()
                try:
                    ai.generate, keep = (lambda p, **k: ai.parse_json(ai._openai_style(base, key, n, p, False, 6000, temperature=0))), ai.generate
                    try:
                        v = audit.check(pick, fx)
                    finally:
                        ai.generate = keep
                    bad = sorted(k for k, x in v.items() if not x["ok"])
                    print(f"BRAIN {kind} {n} {time.time() - t:.0f}s answered {len(v)}/6, says wrong: {bad} (right: A03 C01 F02 I07)", flush=True)
                except Exception as x:  # noqa: BLE001
                    print(f"BRAIN {kind} {n} -- {type(x).__name__} {getattr(x, 'code', '')} {str(x)[:60]}", flush=True)


if __name__ == "__main__":
    main()
