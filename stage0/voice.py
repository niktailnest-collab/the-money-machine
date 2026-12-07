"""Voice track: Kokoro TTS (Apache-2.0, runs on CPU) + Rhubarb lip sync (MIT).

Produces:
  voice.wav          the full dialogue track (24 kHz mono)
  timeline.json      per line: start/end, per word timings (estimated), mouth cues
"""
import json
import os
import re
import subprocess
import sys
import time

import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scene_spec import LINES, VOICES  # noqa: E402

SR = 24000


def trim_silence(x, thr=0.008):
    idx = np.where(np.abs(x) > thr)[0]
    if len(idx) == 0:
        return x
    a = max(0, idx[0] - int(0.03 * SR))
    b = min(len(x), idx[-1] + int(0.06 * SR))
    return x[a:b]


def word_timings(kokoro, text, dur):
    """Spread the line's duration over its words, weighted by phoneme count.
    Punctuation adds a short pause. Good enough for captions in Stage 0;
    later stages replace this with Whisper word timestamps."""
    words = re.findall(r"[\w'’]+[.,!?]*", text)
    weights = []
    for w in words:
        core = re.sub(r"[.,!?]", "", w)
        try:
            ph = kokoro.tokenizer.phonemize(core, "en-us")
            n = len(ph.replace(" ", ""))
        except Exception:
            n = len(core)
        pause = 3.0 if w[-1] in ".?!" else (1.8 if w[-1] == "," else 0.0)
        weights.append((max(n, 1) + 1.0, pause))
    total = sum(a + b for a, b in weights)
    t = 0.0
    out = []
    for w, (a, b) in zip(words, weights):
        d = dur * a / total
        out.append({"word": w, "start": round(t, 3), "end": round(t + d, 3)})
        t += d + dur * b / total
    return out


def rhubarb_cues(rhubarb, wav, text):
    dlg = wav + ".txt"
    with open(dlg, "w") as f:
        f.write(text)
    out = subprocess.run([rhubarb, "-f", "json", "-d", dlg, "--extendedShapes", "GHX",
                          "-r", "phonetic", wav], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)["mouthCues"]


def main(out_dir, model, voices, rhubarb):
    from kokoro_onnx import Kokoro
    os.makedirs(out_dir, exist_ok=True)
    k = Kokoro(model, voices)
    pieces, timeline = [], []
    t = 0.4  # short lead-in
    pieces.append(np.zeros(int(t * SR), np.float32))
    t0 = time.time()
    for i, (spk, text, emo, speed, pause) in enumerate(LINES):
        audio, sr = k.create(text, voice=VOICES[spk], speed=speed, lang="en-us")
        assert sr == SR
        audio = trim_silence(np.asarray(audio, np.float32))
        dur = len(audio) / SR
        line_wav = os.path.join(out_dir, f"line_{i:02d}.wav")
        sf.write(line_wav, audio, SR)
        cues = rhubarb_cues(rhubarb, line_wav, text) if spk != "narrator" else []
        timeline.append({"i": i, "speaker": spk, "text": text, "emotion": emo,
                         "start": round(t, 3), "end": round(t + dur, 3),
                         "words": [dict(w, start=round(w["start"] + t, 3), end=round(w["end"] + t, 3))
                                   for w in word_timings(k, text, dur)],
                         "mouth": [dict(c, start=round(c["start"] + t, 3), end=round(c["end"] + t, 3))
                                   for c in cues]})
        pieces.append(audio)
        pieces.append(np.zeros(int(pause * SR), np.float32))
        t += dur + pause
    voice = np.concatenate(pieces)
    # simple loudness normalisation of the dialogue stem (peak + RMS based)
    rms = np.sqrt(np.mean(voice[np.abs(voice) > 0.01] ** 2))
    voice = voice * (0.12 / max(rms, 1e-6))
    voice = np.clip(voice, -0.95, 0.95)
    sf.write(os.path.join(out_dir, "voice.wav"), voice, SR)
    info = {"duration": round(len(voice) / SR, 3), "lines": timeline,
            "tts_seconds": round(time.time() - t0, 1)}
    with open(os.path.join(out_dir, "timeline.json"), "w") as f:
        json.dump(info, f, indent=1)
    print(f"[voice] {info['duration']}s of dialogue in {info['tts_seconds']}s")


if __name__ == "__main__":
    main(*sys.argv[1:5])
