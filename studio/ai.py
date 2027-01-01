"""One door to the free AI services: Gemini, Mistral (if its free key is set), Groq, GitHub Models, OpenRouter.

generate(prompt, want_json=False, search=False, images=None, max_tokens=8192) -> text (or parsed JSON)
  search=True  lets Gemini look things up on Google and returns the sources it used (see last_sources)
  images=[png or jpg bytes]  sends pictures (Gemini, then Groq's Qwen, OpenRouter, Cloudflare)

Live model lists are read at run time and ordered by studio/models.json, so retired models are skipped.
Every fallback is logged; the caller decides whether to alert the owner.
"""
import atexit
import base64
import json
import os
import re
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREFS = json.load(open(os.path.join(ROOT, "studio", "models.json")))
_live = {}
# Second opinions (the judge, the newcomer, the stranger): able models of another family than the writer. Until 26 Dec 2026 Google's Gemini
# judged what Gemini had written, and spent on it the few good questions a day that the writing needs.
# gpt-oss-120b is no judge: in the exam of 26 Dec 2026 it gave the good script 6.9 and the bad one 7.1. Gemini tells them apart (its older models are
# asked first, so that the newest is left for writing).
JUDGES = re.compile(r"glm-[5-9]|kimi-k[2-9]|deepseek-v[4-9]|gemma-4-31b|qwen3\.8")
BEST_JUDGES = (r"qwen3\.8", r"glm-[5-9]", r"kimi", r"deepseek", r"gemma")  # in this order (studio/exam.py judge)
OPINIONS = ("judge", "newcomer", "short_check")
# Google's bigger free models of the 4 family, each with a small daily allowance of its own. In the exam of 27 Dec 2026 Hydrogen told a good script (6.8)
# from a bad one (3.4) better than any other free AI and named the invented lines: it judges first. Helium wrote the best drafts any free AI has given us
# (exam "pens", same day: it compared the maker's own claims with each other and said what nobody can check): it writes first, the Flash models after it.
BIG = re.compile(r"^gemini-([4-9]-)?(hydrogen|helium)")
FIRST_JUDGE = "hydrogen"
TOP_PEN = re.compile(r"helium")
UA = {"User-Agent": "money-machines/1.0", "Content-Type": "application/json"}
last_sources = []  # [{"title", "url"}] from the last search=True call
_spent = set()  # models whose daily free quota ran out during this run: skipped from then on
_cut = {}  # (service, model) -> answers that were cut off: a free model that can't finish this kind of answer is left alone (26 Dec 2026: two hours lost)
_rest = {}  # (service, model) -> until when it is left alone: it was busy at every try a moment ago
last_finish = ""
last_model = None
asked = {}  # model -> [answers, refusals] of this run, printed at its end: who used up the day's free questions?


@atexit.register
def _tell():
    if asked:
        print("[ai] questions of this run: " + ", ".join(f"{m} {a}" + (f" ({b} refused)" if b else "") for m, (a, b) in sorted(asked.items())), flush=True)


def _cf():
    """Cloudflare Workers AI: (token, account id). New names first (owner, 20 Dec 2026: older keys with the plain
    names already existed), then the old names."""
    tok = os.environ.get("CF_AI_TOKEN") or os.environ.get("CLOUDFLARE_API_TOKEN")
    acc = os.environ.get("CF_AI_ACCOUNT_ID") or os.environ.get("CLOUDFLARE_ACCOUNT_ID")
    return (tok, acc) if tok and acc else (None, None)


class AIUnavailable(Exception):
    pass


def _get(url, headers):
    req = urllib.request.Request(url, headers={**UA, **headers})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())


def models(kind):
    """Live model names for a provider, ordered by the preference patterns in models.json (cached per run)."""
    if kind in _live:
        return _live[kind]
    names = []
    try:
        if kind == "gemini" and os.environ.get("GEMINI_API_KEY"):
            r = _get("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
                     {"x-goog-api-key": os.environ["GEMINI_API_KEY"]})
            names = [m["name"].split("/", 1)[1] for m in r.get("models", [])
                     if "generateContent" in m.get("supportedGenerationMethods", [])
                     and not re.search(r"tts|image|embedding|banana|live|audio", m["name"])]
        elif kind == "groq" and os.environ.get("GROQ_API_KEY"):
            r = _get("https://api.groq.com/openai/v1/models", {"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}"})
            names = [m["id"] for m in r.get("data", []) if m.get("active", True)
                     and not re.search(r"whisper|tts|guard|playai|orpheus|compound", m["id"])]
        elif kind == "mistral" and os.environ.get("MISTRAL_API_KEY"):
            r = _get("https://api.mistral.ai/v1/models", {"Authorization": f"Bearer {os.environ['MISTRAL_API_KEY']}"})
            names = [m["id"] for m in r.get("data", []) if m.get("capabilities", {}).get("completion_chat", True)]
        elif kind == "github" and os.environ.get("GITHUB_MODELS_TOKEN"):
            req = urllib.request.Request("https://models.github.ai/catalog/models", headers={
                **UA, "Authorization": f"Bearer {os.environ['GITHUB_MODELS_TOKEN']}", "Accept": "application/json"})
            r = json.loads(urllib.request.urlopen(req, timeout=60).read())
            names = [m["id"] for m in (r if isinstance(r, list) else r.get("data", []))
                     if "text" in (m.get("supported_output_modalities") or ["text"])]
        elif kind == "openrouter" and os.environ.get("OPENROUTER_API_KEY"):
            r = _get("https://openrouter.ai/api/v1/models", {"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"})
            names = [m["id"] for m in r.get("data", []) if m["id"].endswith(":free")]
        # (owner, 20 Dec 2026: "if it's free, why not": more free services in the chain, each with its own limits)
        elif kind == "nvidia" and os.environ.get("NVIDIA_API_KEY"):
            r = _get("https://integrate.api.nvidia.com/v1/models", {"Authorization": f"Bearer {os.environ['NVIDIA_API_KEY']}"})
            names = [m["id"] for m in r.get("data", []) if not re.search(r"embed|rerank|vision|vl|guard|reward|parse|"
                                                                          r"retriever|clip|safety|coder", m["id"])]
            print(f"[ai] nvidia catalog: {len(names)} chat models, e.g. {names[:12]}", flush=True)
        elif kind == "cloudflare" and _cf()[0]:
            r = _get(f"https://api.cloudflare.com/client/v4/accounts/{_cf()[1]}"
                     "/ai/models/search?task=Text%20Generation&per_page=100",
                     {"Authorization": f"Bearer {_cf()[0]}"})
            names = [m["name"] for m in r.get("result", []) if "lora" not in m["name"]]
        elif kind == "cohere" and os.environ.get("COHERE_API_KEY"):
            r = _get("https://api.cohere.com/v1/models?endpoint=chat",
                     {"Authorization": f"Bearer {os.environ['COHERE_API_KEY']}"})
            names = [m["name"] for m in r.get("models", [])]
    except Exception as e:
        code = getattr(e, "code", "")
        try:
            why = json.loads(e.read().decode())["errors"][0]["message"][:80] if code and kind == "cloudflare" else ""
        except Exception:
            why = ""
        print(f"[ai] could not list {kind} models: {type(e).__name__} {code} {why}".rstrip(), flush=True)
        if kind == "github" and os.environ.get("GITHUB_MODELS_TOKEN"):  # catalog unreadable: try well-known ids
            names = ["openai/gpt-4.1", "openai/gpt-4o", "openai/gpt-4.1-mini", "openai/gpt-4o-mini"]
    def newest_first(ns):  # e.g. gemini-3.6-flash before gemini-3-flash-preview; stable releases before previews
        def key(n):
            v = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)", n)[:1]] or [0.0]
            return (-v[0], "preview" in n or "exp" in n)
        return sorted(ns, key=key)

    ordered = []
    for pat in PREFS[kind]:
        ordered += newest_first([n for n in names if re.search(pat, n, re.I) and n not in ordered])
    if kind == "gemini":  # a few of each kind: until 27 Dec 2026 four full models filled the list and Flash-Lite, the one with the big allowance, was never asked
        big, lite = [n for n in ordered if BIG.search(n)], [n for n in ordered if "lite" in n]
        ordered = [n for n in ordered if n not in big + lite][:4] + sorted(big, key=lambda n: FIRST_JUDGE in n)[:3] + lite[:2]
        _live[kind] = ordered
        return ordered
    _live[kind] = ordered[:4]
    return _live[kind]


def _post(url, body, headers, timeout=180):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={**UA, **headers})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read())


def _gemini(model, prompt, want_json, search, images, max_tokens, temperature=0.7):
    global last_sources, last_finish
    parts = [{"text": prompt}]
    for img in images or []:
        parts.append({"inline_data": {"mime_type": "image/jpeg" if img[:2] == b"\xff\xd8" else "image/png",
                                      "data": base64.b64encode(img).decode()}})
    body = {"contents": [{"parts": parts}], "generationConfig": {"maxOutputTokens": min(65000, max_tokens + 24000), "temperature": temperature}}  # (its thoughts count too: room of their own)
    if search:
        body["tools"] = [{"google_search": {}}]  # JSON mode can't be combined with search; parsed from text below
    elif want_json:
        body["generationConfig"]["responseMimeType"] = "application/json"
    r = _post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", body,
              {"x-goog-api-key": os.environ["GEMINI_API_KEY"]}, timeout=900 if BIG.search(model) else SLOW)  # (the big ones think for minutes)
    cand = r["candidates"][0]
    last_finish = cand.get("finishReason", "")
    if last_finish == "MAX_TOKENS":
        print(f"[ai] {model}: answer cut off at {max_tokens} tokens", flush=True)
    text = "".join(p.get("text", "") for p in cand["content"]["parts"])
    gm = cand.get("groundingMetadata", {})
    last_sources = [{"title": c["web"].get("title", ""), "url": c["web"].get("uri", "")}
                    for c in gm.get("groundingChunks", []) if "web" in c]
    return text


def _ollama(model, prompt, want_json, max_tokens, temperature, images=None, think=False):
    """Our own model on the Kaggle GPU (Ollama's native API). think: for the few hard questions (writing, final decisions); it gets
    room of its own, and when nothing but thoughts comes back the question is asked again without (seen in the 15 Dec 2026 test)."""
    global last_finish
    msg = {"role": "user", "content": prompt}
    if images:
        msg["images"] = [base64.b64encode(i).decode() for i in images]
    body = {"model": model, "stream": False, "think": think, "messages": [msg],
            "options": {"num_ctx": int(os.environ.get("LOCAL_LLM_CTX", "16384")), "temperature": temperature,
                        "num_predict": min(max_tokens, 3500) + 9000 if think else max_tokens}}  # (question, thoughts and answer share one memory: with 17,000 here it overflowed)
    if want_json and not think:  # (a forced format would also force the thoughts)
        body["format"] = "json"
    r = _post(os.environ["LOCAL_LLM_URL"].rstrip("/") + "/api/chat", body, {}, timeout=3600)
    last_finish = r.get("done_reason", "")
    if last_finish == "length":
        print(f"[ai] {model}: answer cut off at {max_tokens} tokens", flush=True)
    text = re.sub(r"<think>.*?</think>", "", r.get("message", {}).get("content", ""), flags=re.S).strip()
    if think and (not text or last_finish == "length"):
        return _ollama(model, prompt, want_json, max_tokens, temperature, images)
    return text


SLOW = 300  # seconds: the able free models think before they answer (at 180 several were given up on in the middle of a good answer)


def _openai_style(url, key, model, prompt, want_json, max_tokens, images=None, temperature=0.7, effort=None):
    global last_finish
    content = prompt
    if images:  # vision models on OpenRouter take pictures as data URLs
        content = [{"type": "text", "text": prompt}] + [
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(i).decode()}}
            for i in images]
    body = {"model": model, "max_tokens": max_tokens, "temperature": temperature,
            "messages": [{"role": "user", "content": content}]}
    if effort:  # gpt-oss counts its reasoning inside max_tokens: keep it short so the answer isn't cut off
        body["reasoning_effort"] = effort
    if want_json:
        body["response_format"] = {"type": "json_object"}
    r = _post(url, body, {"Authorization": f"Bearer {key}"}, timeout=3600 if key == "local" else SLOW)
    last_finish = r["choices"][0].get("finish_reason", "")
    if last_finish == "length":
        print(f"[ai] {model}: answer cut off at {max_tokens} tokens", flush=True)
    content = r["choices"][0]["message"].get("content")
    if not content:
        raise KeyError("empty answer")  # counted as a bad answer and retried
    return content


def parse_json(text):
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1)
    start = min([i for i in (text.find("{"), text.find("[")) if i >= 0] or [0])
    obj, _ = json.JSONDecoder().raw_decode(text[start:])  # ignores any chatter after the JSON
    return obj


def _per_day(raw, why):
    """Is this 429 about today's allowance (skip the model) or only this minute's (wait and retry)?
    Gemini says "exceeded your current quota" for both; the details name the limit (...PerDay... / ...PerMinute...)."""
    if re.search(r"PerDay|per day|daily|free-models-per-day|credits", raw or why, re.I):
        return True
    if re.search(r"PerMinute|per minute|retryDelay|rate.?limit", raw or "", re.I):
        return False
    return bool(re.search(r"quota", why, re.I)) and "retryDelay" not in (raw or "")


def _retry_after(e, raw):
    try:
        h = e.headers.get("retry-after") if e.headers else None
        if h:
            return float(h)
        m = re.search(r'"retryDelay":\s*"(\d+(?:\.\d+)?)s"', raw or "")
        return float(m.group(1)) + 1 if m else None
    except Exception:
        return None


def generate(prompt, want_json=False, search=False, images=None, max_tokens=8192, retries=2, strong=False,
             job=None, temperature=None):
    """strong="best": the full Gemini models only (writing a film; the caller waits when they are used up).
    strong="top": only the very best writer among them. job="facts": the fact checker, Flash first.
    strong=True: only the best free models (Gemini, Groq's gpt-oss-120b). For writing the films: when only
    weaker models are left for the day, it is better to wait for tomorrow than to write worse (owner, 14 Dec 2026:
    no rush, results must be good).
    job="bulk": reading/extracting web pages and other high-volume work. Uses the free models with the largest daily
    allowances (Gemini Flash-Lite ~500/day, Groq, OpenRouter) and keeps Gemini Flash (~20/day free, Dec 2026) for
    writing and judging. Low temperature, low reasoning effort.
    temperature: defaults to 0.3 for JSON / bulk work and 0.8 for free writing."""
    global last_model, last_finish
    if temperature is None:
        temperature = 0.3 if (want_json or job == "bulk") else 0.8
    tried = []
    if images and os.environ.get("LOCAL_VL") == "1" and "local" not in _spent:  # on Kaggle: the GPU's own vision AI
        try:
            from studio import local_vl
            text = local_vl.generate(prompt, images, max_tokens)
            last_model = f"local:{local_vl.name()}"
            return parse_json(text) if want_json else text
        except (json.JSONDecodeError, KeyError, IndexError) as e:
            tried.append(f"local bad answer ({type(e).__name__})")
        except Exception as e:
            tried.append(f"local {type(e).__name__}")
            if "no local vision model" in str(e):
                _spent.add("local")
    order = [("gemini", m) for m in models("gemini")]
    size = len(prompt) // 3.5  # rough token count of the question
    if not search and not images:  # backups can't search Google
        order += [("mistral", m) for m in models("mistral")]
        order += [("groq", m) for m in models("groq") if size + min(max_tokens, 8000) < 8000 or "120b" not in m]
        if os.environ.get("GITHUB_MODELS_ON") == "1":  # off: the service answered with web pages, not AI (13 Dec 2026)
            order += [("github", m) for m in models("github") if size < 7500]  # 8k in / 4k out per request
        order += [("openrouter", m) for m in models("openrouter")]
        extra = [(k, m) for k in ("nvidia", "cloudflare", "cohere") for m in models(k)[:2]]
        if job == "bulk":  # (routine work goes to the high-volume free services first, saving the scarce ones)
            order = extra + order
        else:
            order += extra
    elif images and not search:  # pictures: Groq's Qwen saw best of all backups (tried side by side on 26 Dec 2026,
        # studio/try_models.py), at most 3 pictures at once; then OpenRouter's and Cloudflare's free vision models
        if len(images) <= 3:
            order += [("groq", m) for m in models("groq") if re.search(r"qwen3\.[6-9]|qwen[4-9]|vl|vision|llama-4", m)]
        order += [("openrouter", m) for m in models("openrouter") if re.search(r"vl|vision|gemma|llama-4", m)]
        order += [("cloudflare", m) for m in models("cloudflare") if re.search(r"qwen3\.[6-9]|gemma-[4-9]|vision|llama-4|mistral-small-3", m)]
    if strong == "best":  # the documentary writer: only the full Gemini models; none left today = wait for the reset
        order = [o for o in order if o[0] == "gemini" and "lite" not in o[1]]
        if job != "facts":  # (the fact checker is content with Flash)
            order.sort(key=lambda o: not TOP_PEN.search(o[1]))
    elif strong == "top":  # only the best writer, or an honest no
        order = [o for o in order if o[0] == "gemini" and TOP_PEN.search(o[1])]
    elif strong and job in OPINIONS and not images:
        able = [o for o in order + [("cloudflare", m) for m in models("cloudflare")] if o[0] in ("openrouter", "cloudflare", "groq") and JUDGES.search(o[1])]
        able.sort(key=lambda o: next((i for i, p in enumerate(BEST_JUDGES) if re.search(p, o[1])), 9))
        google = [o for o in order if o[0] == "gemini" and "lite" not in o[1]]
        first = [o for o in google if FIRST_JUDGE in o[1]]
        order = list(dict.fromkeys(first + able + [o for o in google if not BIG.search(o[1])][::-1] + google))
    elif strong:
        order = [o for o in order if (o[0] == "gemini" and "lite" not in o[1]) or "120b" in o[1]]
        if job == "check":  # the literal first look at the sources: gpt-oss is good at exactly that, and Google's few questions stay for the writing
            order = [o for o in order if o[0] != "gemini"] + [("gemini", m) for m in models("gemini") if "lite" in m] + [o for o in order if o[0] == "gemini" and not BIG.search(o[1])]
    if job == "bulk" and not search:  # Flash-Lite first, full Flash last (it's the scarce one)
        lite = [o for o in order if o[0] == "gemini" and "lite" in o[1]]
        flash = [o for o in order if o[0] == "gemini" and "lite" not in o[1]]
        order = lite + [o for o in order if o[0] != "gemini"] + flash
    if not strong and job != "bulk":  # small everyday questions, pictures and Google searches: the big allowance first, then the older models; the newest stay for writing
        google = [o for o in order if o[0] == "gemini"]
        lite, full = [o for o in google if "lite" in o[1]], [o for o in google if "lite" not in o[1] and not BIG.search(o[1])]
        order = (full[::-1] + lite if images else lite + full[::-1]) + [o for o in order if o[0] != "gemini"]
    if os.environ.get("LOCAL_LLM_URL") and not images and not search and job not in OPINIONS:
        # on Kaggle: our own open models on the GPU (no daily limit). Judging stays with a different model family.
        # Writing: LOCAL_LLM_MODEL (Gemma 4 31B, best in the 15 Dec 2026 test); structured layout work:
        # LOCAL_LLM_FAST (Qwen3 30B-A3B, 7x faster).
        m = os.environ.get("LOCAL_LLM_FAST") if job == "layout" and os.environ.get("LOCAL_LLM_FAST") else \
            os.environ.get("LOCAL_LLM_MODEL", "local")
        order = [("local", m)] + order
    if os.environ.get("LOCAL_LLM_URL") and images and os.environ.get("LOCAL_LLM_EYES"):  # (a model that can see, too)
        order = [("local", os.environ["LOCAL_LLM_EYES"])] + order
    if os.environ.get("LOCAL_LLM_URL") and job in OPINIONS and os.environ.get("LOCAL_LLM_JUDGE"):  # another family than the writer
        order = [("local", os.environ["LOCAL_LLM_JUDGE"])] + order
    tried += [f"{k}:{m} HTTP 429 used up earlier in this run" for k, m in order if (k, m) in _spent]
    order = [o for o in order if o not in _spent]
    order = [o for o in order if _rest.get(o, 0) < time.time()] or order
    effort = "low" if (job == "bulk" or want_json) else "medium"
    for kind, model in order:
        key = {"gemini": "GEMINI_API_KEY", "groq": "GROQ_API_KEY", "openrouter": "OPENROUTER_API_KEY",
               "mistral": "MISTRAL_API_KEY", "github": "GITHUB_MODELS_TOKEN", "local": "LOCAL_LLM_URL",
               "nvidia": "NVIDIA_API_KEY", "cloudflare": "CLOUDFLARE_API_TOKEN", "cohere": "COHERE_API_KEY"}[kind]
        secret = _cf()[0] if kind == "cloudflare" else os.environ.get(key)
        if not secret:
            continue
        for attempt in range(retries + 1):
            try:
                if kind == "local":
                    text = _ollama(model, prompt, want_json, max_tokens, temperature, images, think=strong == "best" and bool(os.environ.get("LOCAL_LLM_THINK")))
                elif kind == "gemini":
                    text = _gemini(model, prompt, want_json, search, images, max_tokens, temperature)
                elif kind == "groq":
                    text = _openai_style("https://api.groq.com/openai/v1/chat/completions", os.environ[key], model,
                                         prompt, want_json, min(max_tokens, 8000), images, temperature=temperature,
                                         effort=effort if "gpt-oss" in model else None)
                elif kind == "mistral":
                    text = _openai_style("https://api.mistral.ai/v1/chat/completions", os.environ[key], model,
                                         prompt, want_json, max_tokens)
                elif kind == "github":
                    text = _openai_style("https://models.github.ai/inference/chat/completions", os.environ[key],
                                         model, prompt, want_json, min(max_tokens, 4000))
                elif kind == "nvidia":
                    text = _openai_style("https://integrate.api.nvidia.com/v1/chat/completions", os.environ[key],
                                         model, prompt, want_json, min(max_tokens, 8000), temperature=temperature)
                elif kind == "cloudflare":
                    text = _openai_style(f"https://api.cloudflare.com/client/v4/accounts/"
                                         f"{_cf()[1]}/ai/v1/chat/completions",
                                         _cf()[0], model, prompt, want_json, min(max_tokens, 4000), images,
                                         temperature=temperature)
                elif kind == "cohere":
                    text = _openai_style("https://api.cohere.ai/compatibility/v1/chat/completions", os.environ[key],
                                         model, prompt, want_json, min(max_tokens, 4000), temperature=temperature)
                else:
                    text = _openai_style("https://openrouter.ai/api/v1/chat/completions", os.environ[key], model,
                                         prompt, want_json, max_tokens, images, temperature=temperature)
                last_model = f"{kind}:{model}"
                asked.setdefault(last_model, [0, 0])[0] += 1
                return parse_json(text) if want_json else text
            except urllib.error.HTTPError as e:
                raw = ""
                try:
                    raw = e.read().decode("utf-8", "replace")
                    why = json.loads(raw).get("error", {})
                    why = (why.get("message") if isinstance(why, dict) else str(why))[:200]
                except Exception:
                    why = ""
                cap = re.search(r"limit: (\d+)", raw)  # (Google says which allowance: 0 means this model isn't free)
                tried.append(f"{kind}:{model} HTTP {e.code} " + (f"[allowance {cap.group(1)}] " if cap else "") + why)
                asked.setdefault(f"{kind}:{model}", [0, 0])[1] += 1
                wait = _retry_after(e, raw)
                if re.search(r"too large|too long|maximum context|tokens_limit|context length", why + raw, re.I):
                    break  # this model can't take a request this size: next model, no waiting
                if e.code == 429 and _per_day(raw, why):
                    _spent.add((kind, model))  # today's free allowance is used up: go straight to the next model
                    break
                if e.code in (500, 503) and kind == "gemini" and strong and attempt >= 1:  # (every try may count as one of its 20 a day: ask another, come back later)
                    _rest[(kind, model)] = time.time() + 600
                    break
                if e.code in (429, 500, 503) and attempt < retries:
                    # per-minute limit or busy: wait as long as the service asks (up to 70 s), then retry
                    time.sleep(min(70, wait or 15 * (attempt + 1)))
                    continue
                if e.code in (429, 500, 503):
                    _rest[(kind, model)] = time.time() + 600
                break
            except (json.JSONDecodeError, KeyError, IndexError) as e:
                tried.append(f"{kind}:{model} bad answer ({type(e).__name__})")
                if last_finish in ("length", "MAX_TOKENS") and kind not in ("local", "gemini"):
                    _cut[(kind, model)] = _cut.get((kind, model), 0) + 1
                    if _cut[(kind, model)] >= 3:
                        _rest[(kind, model)] = time.time() + 5400
                    break  # (the same question gets the same endless answer: next model)
                if attempt < retries:
                    continue
                break
            except Exception as e:
                tried.append(f"{kind}:{model} {type(e).__name__}")
                asked.setdefault(f"{kind}:{model}", [0, 0])[1] += 1
                if kind == "gemini" and BIG.search(model):  # (it hung for ten minutes: not again for a while)
                    _rest[(kind, model)] = time.time() + 5400
                if kind in ("nvidia", "cloudflare", "cohere") and "Timeout" in type(e).__name__:
                    _spent.add((kind, model))  # (a slow free service is skipped for the rest of this run)
                break
    online = [t for t in tried if not t.startswith("local")]
    quota = online and sum(" HTTP 429" in t or (t.startswith("gemini") and " HTTP 503" in t) for t in online) * 2 >= len(online)  # (Google overrun by others is a wait too, not our fault)
    try:  # mostly "free quota used up" (429s): the conductor waits for the daily reset instead of counting a failure
        if not quota:
            raise RuntimeError("not a quota problem")  # a real fault must be counted, so the owner hears of it
        import datetime
        json.dump({"at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                   "tried": tried[-12:]}, open(os.path.join(ROOT, "data", "ai_exhausted.json"), "w"), indent=1)
    except Exception:
        pass
    raise AIUnavailable("no free AI answered: " + "; ".join(tried))
