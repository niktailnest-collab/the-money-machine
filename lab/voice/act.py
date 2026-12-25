"""One continuous, directed performance per voice (Gemini 3.8 Flash TTS, free tier), then measured: words right? same voice throughout? alive?"""
import base64, json, os, re, sys, time, urllib.request, difflib
import numpy as np, soundfile as sf
J = json.load(open("lab/voice/script.json")); os.makedirs("out", exist_ok=True); K = os.environ["GEMINI_API_KEY"]; R = []
def post(path, body):
    q = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/" + path, json.dumps(body).encode(), {"x-goog-api-key": K, "Content-Type": "application/json"})
    try: return json.loads(urllib.request.urlopen(q, timeout=300).read()), None
    except urllib.error.HTTPError as e: return None, f"{e.code} {e.read().decode()[:400]}"
    except Exception as e: return None, type(e).__name__
def audio(o):
    if isinstance(o, dict):
        if isinstance(o.get("data"), str) and len(o["data"]) > 5000: return o["data"]
        for v in o.values():
            r = audio(v)
            if r: return r
    if isinstance(o, list):
        for v in o:
            r = audio(v)
            if r: return r
def f0(x, sr):
    n, h, o = int(.04 * sr), int(.01 * sr), []
    for i in range(0, len(x) - n, h):
        f = x[i:i + n] * np.hanning(n)
        if np.sqrt((f ** 2).mean()) < .01: continue
        a = np.fft.irfft(abs(np.fft.rfft(f, 2 * n)) ** 2); lo, hi = int(sr / 400), int(sr / 65); k = lo + np.argmax(a[lo:hi])
        if a[k] > .45 * a[0]: o.append(sr / k)
    return np.array(o)
def judge(f, mime):
    """A model that can listen gives a second opinion; it is told to be harsh and to quote what sounds flat."""
    q = """You are a strict casting director for documentary narration. Listen to the whole recording. Return JSON only: {"emotion":1-10,"natural":1-10,"same_voice_throughout":1-10,"range":"one sentence on how the feeling changes","flattest_line":"quote","most_alive_line":"quote","sounds_like_ai":"what gives it away, if anything","would_keep_listening":1-10}. 5 is an average AI voice, 8 a good human narrator, 10 the best you have heard."""
    for m in ("gemini-flash-latest", "gemini-3.8-flash", "gemini-3-flash-preview", "gemini-2.5-flash"):
        for _ in range(2):
            o, e = post(f"models/{m}:generateContent", dict(contents=[dict(parts=[dict(inline_data=dict(mime_type=mime, data=base64.b64encode(open(f, "rb").read()).decode())), dict(text=q)])], generationConfig=dict(responseMimeType="application/json", temperature=0)))
            if o:
                try: return json.loads(o["candidates"][0]["content"]["parts"][-1]["text"]) | dict(by=m)
                except Exception as x: e = str(x)
            print("judge", m, str(e)[:160], flush=True); time.sleep(20)
    return {}
for f in ("old1_male", "old2_female"): print("JUDGE", f, json.dumps(judge(f"lab/voice/{f}.mp3", "audio/mpeg")), flush=True)
import whisper; W = whisper.load_model("small.en"); norm = lambda s: re.sub(r"[^a-z0-9 ]", " ", re.sub(r"<[^>]+>", " ", s.lower()).replace("-", " ")).split()
for v in sys.argv[1].split(","):
    for model in ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"):
        body = dict(model=model, input=[dict(type="user_input", content=[dict(type="text", text=t, annotations=[dict(type="speech_metadata", style=f"{s}. {J['overall']}")]) for _, t, s in J["lines"]])], response_format=dict(type="audio"), generation_config=dict(speech_config=[dict(voice=v)]))
        o, err = post("interactions", body); d = audio(o) if o else None; print(v, model, err or ("audio" if d else str(o)[:300]), flush=True)
        if d: break
        time.sleep(20)
    if not d: continue
    f = f"out/{v}.wav"; open(f, "wb").write(base64.b64decode(d))
    if open(f, "rb").read(4) != b"RIFF": sf.write(f, np.frombuffer(open(f, "rb").read(), "<i2"), 24000)
    x, sr = sf.read(f); r = W.transcribe(f, word_timestamps=True, language="en"); ws = [[w["word"].strip(), round(w["start"], 2), round(w["end"], 2)] for g in r["segments"] for w in g["words"]]
    say = " ".join(t for _, t, _ in J["lines"]); p = f0(x, sr); st = 12 * np.log2(p / np.median(p)); q = [np.median(c) for c in np.array_split(p, 10)]
    R.append(dict(voice=v, model=model, sec=round(len(x) / sr, 1), score=round(difflib.SequenceMatcher(None, norm(say), norm(r["text"])).ratio(), 3), median=round(float(np.median(p))), spread=round(float(np.percentile(st, 95) - np.percentile(st, 5)), 1), heard=r["text"], words=ws)); print({k: R[-1][k] for k in R[-1] if k != "words"}, flush=True); R[-1]["judge"] = judge(f, "audio/wav"); print("JUDGE", v, json.dumps(R[-1]["judge"]), flush=True); json.dump(R, open("out/report.json", "w")); time.sleep(25)
