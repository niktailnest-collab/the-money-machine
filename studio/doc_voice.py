"""The narrator: one person, one voice, performed in long takes with a note for every line (Gemini TTS, free: 10 requests a day;
a film needs 5 or 6). Never line by line: that is what made the voice change in the middle of a film (owner, 25 Dec 2026).

python studio/doc_voice.py <slug> OUT [EARLIER]
  OUT/voice.wav + OUT/voice.json      the film's narration and when every line and word is spoken
  OUT/short.wav + OUT/short.json      the Short's
  OUT/takes/<key>.wav                 every take, reused on the next run (EARLIER = a folder with an earlier run's takes)
"""
import base64
import datetime
import difflib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

import numpy as np
import soundfile as sf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import doc as D  # noqa: E402

VOICE = "Sadaltager"
API = "https://generativelanguage.googleapis.com/v1beta/"
MANNER = ("A real person talking to a good friend, not performing. Full normal speaking voice, never whispered, never breathy. Brisk, uneven, "
          "conversational pace. Same person and same distance from the microphone throughout")
TAKE_WORDS = 300      # about two minutes: long enough to be one performance, short enough to stay good
SR = 24000
NARRATOR_HZ = 139.5   # where this narrator's voice sits (the sample the owner heard, 25 Dec 2026): the same in every film
PITCH_OFF = 3.6       # semitones a take may sit away from it: up to here it is brought back gently (steady), further away it is recorded again
STEADY_TO = 1.0       # (28 Dec 2026: half of the day's ten recordings went on takes that were only a little low)
LEAD_CHAPTER = .85    # a breath between chapters


class Busy(Exception):
    """The free allowance is used up: not a fault, the work so far is kept and continues after the reset."""


def post(path, body=None):
    q = urllib.request.Request(API + path, json.dumps(body).encode() if body else None,
                               {"x-goog-api-key": os.environ["GEMINI_API_KEY"], "Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(q, timeout=420).read())


def tts_models():
    """The voice models on offer today, the best kind first ("flash" before "lite"; the newest first)."""
    try:
        names = [m["name"].split("/")[-1] for m in post("models?pageSize=200").get("models", [])]
    except Exception:
        names = []
    names = [n for n in names if "tts" in n and "pro" not in n]
    ver = lambda n: tuple(int(x) for x in re.findall(r"\d+", n)[:2])  # noqa: E731
    good = sorted([n for n in names if "lite" not in n], key=ver, reverse=True) + sorted([n for n in names if "lite" in n], key=ver, reverse=True)
    return list(dict.fromkeys(good + ["gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"]))


def audio_in(o):
    if isinstance(o, dict):
        if isinstance(o.get("data"), str) and len(o["data"]) > 5000:
            return o["data"]
        o = list(o.values())
    if isinstance(o, list):
        for v in o:
            r = audio_in(v)
            if r:
                return r


def perform(lines, model, path):
    body = dict(model=model, response_format=dict(type="audio"), generation_config=dict(speech_config=[dict(voice=VOICE)]),
                input=[dict(type="user_input", content=[dict(type="text", text=ln["say"], annotations=[
                    dict(type="speech_metadata", style=f"{ln.get('act') or 'plain, warm, telling a friend'}. {MANNER}")]) for ln in lines])])
    for k in range(5):
        try:
            d = audio_in(post("interactions", body))
            if d:
                break
            raise RuntimeError("no audio in the answer")
        except urllib.error.HTTPError as e:
            why = e.read().decode("utf-8", "replace")[:500]
            print(f"[voice] {model}: HTTP {e.code} {why[:160]}", flush=True)
            if e.code == 429 and re.search(r"day|daily|quota", why, re.I):
                raise Busy(model)
            if e.code in (400, 404):
                raise LookupError(model)
        except (RuntimeError, TimeoutError, urllib.error.URLError, OSError) as e:
            print(f"[voice] {model}: {type(e).__name__} {str(e)[:120]}", flush=True)
        time.sleep(20 + 25 * k)
    else:
        raise Busy(model)
    raw = base64.b64decode(d)
    if raw[:4] == b"RIFF":
        open(path + ".tmp", "wb").write(raw)
        x, sr = sf.read(path + ".tmp")
        os.remove(path + ".tmp")
    else:
        x, sr = np.frombuffer(raw, "<i2") / 32768, SR
    x = x if x.ndim == 1 else x.mean(1)
    if sr != SR:
        x = np.interp(np.arange(int(len(x) * SR / sr)) * sr / SR, np.arange(len(x)), x)
    sf.write(path, x, SR)


# ------------------------------------------------------------------------------------------------ measuring a take
def pitch(x):
    n, h, o = int(.04 * SR), int(.02 * SR), []
    for i in range(0, len(x) - n, h):
        f = x[i:i + n] * np.hanning(n)
        if np.sqrt((f ** 2).mean()) < .01:
            continue
        a = np.fft.irfft(abs(np.fft.rfft(f, 2 * n)) ** 2)
        lo, hi = int(SR / 400), int(SR / 65)
        k = lo + np.argmax(a[lo:hi])
        if a[k] > .45 * a[0]:
            o.append(SR / k)
    return float(np.median(o)) if o else 0.0


def steady(x, hz, ref, most=2.5):
    """A take that sits a little low or high is moved towards the narrator's own pitch: same length, same voice colour (formants kept).
    Every take ends close to the others, so the voice doesn't change from chapter to chapter."""
    off = 12 * np.log2(hz / ref) if hz and ref else 0
    move = -np.sign(off) * min(most, abs(off) - STEADY_TO)
    if abs(off) <= STEADY_TO + .3:
        return x
    try:
        r = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", f"rubberband=pitch={2 ** (move / 12):.5f}:formant=preserved:pitchq=quality",
                            "-f", "f32le", "-ar", str(SR), "-ac", "1", "-"], input=np.asarray(x, "<f4").tobytes(), capture_output=True, timeout=600)
        y = np.frombuffer(r.stdout, "<f4").astype(float)
        if r.returncode or abs(len(y) - len(x)) > .05 * SR:
            raise RuntimeError(r.stderr.decode("utf-8", "replace")[-160:] or f"{len(y)} samples instead of {len(x)}")
    except (OSError, RuntimeError, subprocess.SubprocessError) as e:
        print(f"[voice] pitch left as recorded: {type(e).__name__} {e}", flush=True)
        return x
    print(f"[voice] pitch moved by {move:+.1f} semitones ({hz:.0f} -> {pitch(y):.0f} Hz)", flush=True)
    return np.pad(y, (0, max(0, len(x) - len(y))))[:len(x)]


def quiet(x):
    """Which 10 ms slices are silence."""
    h = SR // 100
    e = np.sqrt((x[:len(x) // h * h].reshape(-1, h) ** 2).mean(1) + 1e-12)
    return e < max(.0035, np.percentile(e, 95) * .035)


def runs(q):
    """Silent stretches as [start, end) in seconds."""
    out, i = [], 0
    while i < len(q):
        if q[i]:
            j = i
            while j < len(q) and q[j]:
                j += 1
            out.append((i / 100, j / 100))
            i = j
        else:
            i += 1
    return out


_W = {}


def hear(path):
    if not _W:
        import whisper
        _W["m"] = whisper.load_model("small.en")
    r = _W["m"].transcribe(path, word_timestamps=True, language="en")
    return [[w["word"].strip(), float(w["start"]), float(w["end"])] for g in r["segments"] for w in g["words"]]


def tok(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def said(lines, heard):
    """(how much of the script is heard, stretches of the script that are missing)."""
    w = lambda s: [t for t in (tok(x) for x in D.digits(s).split()) if t]  # noqa: E731
    a, b = w(" ".join(ln["say"] for ln in lines)), w(" ".join(h[0] for h in heard))
    m = difflib.SequenceMatcher(None, a, b, False)
    gone = [" ".join(a[i:j]) for t, i, j, k, n in m.get_opcodes() if t == "delete" or (t == "replace" and (j - i) - (n - k) > 1)]
    return m.ratio(), [g for g in gone if len(g.split()) > 1]


def line_times(lines, x, heard):
    """When each line starts and ends, and each of its words. The listener's word times can be off by a second around a
    performed pause ("he got back... nothing"), so every start is moved to where sound really begins."""
    q = quiet(x)
    sil = runs(q)
    onset = lambda t: next((b for a, b in sil if a - .02 <= t < b), t)  # noqa: E731
    H = [[tok(w), onset(a), max(onset(a) + .05, b)] for w, a, b in heard]
    S = [(i, tok(w), w) for i, ln in enumerate(lines) for w in ln["say"].split() if tok(w)]
    m = difflib.SequenceMatcher(None, [s[1] for s in S], [h[0] for h in H], False)
    at = {}
    for a, b, n in m.get_matching_blocks():
        for k in range(n):
            at[a + k] = b + k
    first, last = {}, {}
    for k, (i, _, _) in enumerate(S):
        if k in at:
            first.setdefault(i, at[k])
            last[i] = at[k]
    n = len(lines)
    cut = [0.0] * (n + 1)
    cut[n] = len(x) / SR
    for i in range(1, n):
        lo = next((H[last[j]][1] for j in range(i - 1, -1, -1) if j in last), 0.0)
        hi = next((H[first[j]][1] for j in range(i, n) if j in first), len(x) / SR)
        inside = [(a, b) for a, b in sil if b > lo + .05 and a < hi + .05]
        a, b = max(inside, key=lambda r: r[1] - r[0]) if inside else (hi, hi)
        cut[i] = max(cut[i - 1] + .2, b)
    cut[0] = next((b for a, b in sil if a < .02), 0.0)
    out = []
    for i, ln in enumerate(lines):
        end = next((a for a, b in reversed(sil) if b >= cut[i + 1] - .05 and a < cut[i + 1] and a > cut[i]), cut[i + 1])
        ws = [[w, round(H[at[k]][1], 2)] for k, (j, _, w) in enumerate(S) if j == i and k in at and cut[i] - .3 <= H[at[k]][1] <= cut[i + 1]]
        out.append(dict(id=ln["id"], t0=round(cut[i], 3), t1=round(end, 3), words=ws))
    return out


def tighten(x, times, longest=.66, to=.46):
    """Pauses that outstay their welcome are shortened (never the words around them); returns the new sound and times."""
    keep, shift, pos = [], [], 0.0
    for a, b in runs(quiet(x)):
        if b - a > longest and a > .05:
            c0, c1 = a + to / 2, b - to / 2
            keep.append((pos, c0))
            shift.append((c1, c1 - c0))
            pos = c1
    keep.append((pos, len(x) / SR))
    f = int(.02 * SR)
    ramp = np.linspace(0, 1, f)
    y = np.zeros(0)
    for a, b in keep:
        s = x[int(a * SR):int(b * SR)].copy()
        if len(y) and len(s) > f:
            y[-f:] *= ramp[::-1]
            s[:f] *= ramp
        y = np.concatenate([y, s])
    new = lambda t: t - sum(d for c, d in shift if t >= c - .001)  # noqa: E731
    for r in times:
        r["t0"], r["t1"] = round(new(r["t0"]), 3), round(new(r["t1"]), 3)
        r["words"] = [[w, round(new(t), 2)] for w, t in r["words"]]
    return y, times


def takes_of(doc):
    """The film's lines grouped into takes: whole chapters, up to TAKE_WORDS words each."""
    out, cur, n = [], [], 0
    for ch in doc["chapters"]:
        w = sum(len(x["say"].split()) for x in ch["lines"])
        if cur and n + w > TAKE_WORDS:
            out.append(cur)
            cur, n = [], 0
        cur = cur + ch["lines"]
        n += w
    return out + ([cur] if cur else [])


def record(lines, model, out, earlier, ref):
    """One take that says every word in the film's own voice: up to 3 tries, the best one kept."""
    base = D.key([[ln["say"], ln.get("act")] for ln in lines] + [VOICE, MANNER])
    best = None
    for k in range(3):
        name = f"{base}_{k}.wav"
        p = os.path.join(out, "takes", name)
        if not os.path.exists(p) and earlier and os.path.exists(os.path.join(earlier, "takes", name)):
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "wb").write(open(os.path.join(earlier, "takes", name), "rb").read())
        if not os.path.exists(p):
            if best and best["fail"] < .5 and k == 2:
                break  # (a small flaw isn't worth the last of the day's free requests)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            try:
                perform(lines, model, p)
            except Busy:
                if best and best["fail"] < 1:
                    break
                raise
        x = sf.read(p)[0]
        heard = hear(p)
        ratio, gone = said(lines, heard)
        hz = pitch(x)
        off = abs(12 * np.log2(hz / ref)) if ref and hz else 0
        pace = sum(len(ln["say"].split()) for ln in lines) / (len(x) / SR) * 60
        fail = max(0, .95 - ratio) * 10 + .6 * len(gone) + max(0, off - PITCH_OFF) * .6 + (1 if not 95 <= pace <= 235 else 0)
        print(f"[voice] take {base} {k + 1}: words {ratio:.3f}, missing {gone[:3]}, pitch {hz:.0f} Hz ({off:.1f} st off), {pace:.0f} words/min", flush=True)
        if best is None or fail < best["fail"]:
            best = dict(fail=fail, x=x, heard=heard, hz=hz, ratio=ratio, gone=gone, off=off)
        if fail == 0:
            break
    return best


def build(takes, starts, model, out, earlier, ref, name):
    """Records the takes and joins them into one narration. starts = ids of lines that open a chapter."""
    y, T, notes = np.zeros(int(.02 * SR)), [], []
    for lines in takes:
        b = record(lines, model, out, earlier, ref)
        b["x"] = steady(b["x"], b["hz"], ref)
        if b["fail"] > 1:
            notes.append(f"a take of {lines[0]['id']} to {lines[-1]['id']} isn't perfect (words {b['ratio']:.2f}, missing {b['gone'][:2]}, pitch {b['off']:.1f} semitones off)")
        q = quiet(b["x"])
        x = b["x"] * .075 / max(1e-4, np.sqrt((b["x"][:len(q) * (SR // 100)][np.repeat(~q, SR // 100)] ** 2).mean()))  # every take equally loud
        x = np.clip(x, -.98, .98)
        times = line_times(lines, x, b["heard"])
        x, times = tighten(x, times)
        for i, r in enumerate(times):  # laid down line by line, with a breath before a new chapter
            a = r["t0"]
            e = times[i + 1]["t0"] if i + 1 < len(times) else len(x) / SR
            gap = (LEAD_CHAPTER if r["id"] in starts and T else .32 if i == 0 and T else 0)
            y = np.concatenate([y, np.zeros(int(gap * SR))])
            d = len(y) / SR - a
            T.append(dict(id=r["id"], t0=round(r["t0"] + d, 3), t1=round(min(r["t1"], e) + d, 3), words=[[w, round(t + d, 2)] for w, t in r["words"]]))
            seg = x[int(a * SR):int(e * SR)].copy()
            f = min(len(seg), int(.008 * SR))
            seg[:f] *= np.linspace(0, 1, f)
            seg[-f:] *= np.linspace(1, 0, f)
            y = np.concatenate([y, seg])
    sf.write(os.path.join(out, f"{name}.wav"), y, SR)
    json.dump(dict(voice=VOICE, model=model, sec=round(len(y) / SR, 2), pitch=round(ref or 0), notes=notes, lines=T), open(os.path.join(out, f"{name}.json"), "w"), indent=1)
    print(f"[voice] {name}: {len(y) / SR:.1f} s, {len(T)} lines; {'; '.join(notes) or 'all takes fine'}", flush=True)
    return ref


def main(slug, out, earlier=None):
    doc = D.load(slug)
    os.makedirs(out, exist_ok=True)
    saved = next((json.load(open(os.path.join(d, "model.json")))["model"] for d in (out, earlier) if d and os.path.exists(os.path.join(d, "model.json"))), None)
    models = [saved] if saved else tts_models()  # a film stays with the voice model it started with
    for n, model in enumerate(models):
        try:
            starts = {c["lines"][0]["id"] for c in doc["chapters"]}
            ref = NARRATOR_HZ  # (a Short of its own has no film: it is held to the narrator's own pitch)
            if not D.is_short(doc):
                ref = build(takes_of(doc), starts, model, out, earlier, NARRATOR_HZ, "voice")
            build([doc["short"]["lines"]], set(), model, out, earlier, ref, "short")
            return
        except LookupError:  # this model is gone or refuses the request: the next kind
            continue
        except Busy as e:
            done = os.path.isdir(os.path.join(out, "takes")) and os.listdir(os.path.join(out, "takes"))
            if done or n == len(models) - 1:  # never two different voice models in one film: wait for the reset instead
                json.dump({"model": model}, open(os.path.join(out, "model.json"), "w"))
                json.dump({"at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "tried": [f"voice {e}: free allowance used up"]},
                          open(os.path.join(ROOT, "data", "ai_exhausted.json"), "w"), indent=1)
                raise SystemExit(f"[voice] today's free recordings are used up; {len(done or [])} take(s) are kept and the rest follows after the reset")
    raise SystemExit("[voice] no voice model answered")


if __name__ == "__main__":
    main(*sys.argv[1:4])
