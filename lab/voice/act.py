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
    R.append(dict(voice=v, model=model, sec=round(len(x) / sr, 1), score=round(difflib.SequenceMatcher(None, norm(say), norm(r["text"])).ratio(), 3), median=round(float(np.median(p))), spread=round(float(np.percentile(st, 95) - np.percentile(st, 5)), 1), heard=r["text"], words=ws)); print({k: R[-1][k] for k in R[-1] if k != "words"}, flush=True); json.dump(R, open("out/report.json", "w")); time.sleep(25)
