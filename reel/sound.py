"""The film's sound: the narrator in front, one score that follows the chapters, and a sound for what is seen to happen.

python reel/sound.py FILM.json CUES.json VOICE.wav MUSIC_DIR PICTURE.mp4 OUT.mp4
Small sounds are made here in code (ours); rooms, keys and paper come from assets/sfx (CC0, listed in LICENSES.csv).
"""
import json
import os
import subprocess
import sys
import zlib

import numpy as np
import soundfile as sf
from scipy.signal import butter, fftconvolve, lfilter, resample_poly, sosfilt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SR = 48000
rng = np.random.default_rng(4)
T = lambda s: np.arange(int(s * SR)) / SR
db = lambda x: 10 ** (x / 20)


def band(x, lo, hi):
    return sosfilt(butter(2, [lo, hi], "band", fs=SR, output="sos"), x)


def low(x, f):
    return sosfilt(butter(2, f, fs=SR, output="sos"), x)


def body(f0, f1, s, k=6.0):
    t = T(s)
    return np.sin(2 * np.pi * np.cumsum(f1 + (f0 - f1) * np.exp(-t * 30)) / SR) * np.exp(-t * k)


def nz(s):
    return rng.normal(0, 1, int(s * SR))


def made():
    """Every small sound, soft and short, tuned to each other so that a busy scene never turns into noise."""
    t = T
    S = dict(
        pop=body(620, 390, .12, 34) * .5 + band(nz(.12), 900, 3000) * np.exp(-t(.12) * 90) * .1,
        tock=body(240, 165, .16, 26) * .7 + band(nz(.16), 1500, 5000) * np.exp(-t(.16) * 160) * .16,
        tick=band(nz(.05), 2500, 7000) * np.exp(-t(.05) * 190) * .4 + np.sin(2 * np.pi * 1900 * t(.05)) * np.exp(-t(.05) * 150) * .12,
        thud=body(120, 52, .5, 9) * .9 + low(nz(.5), 420) * np.exp(-t(.5) * 26) * .5,
        block=body(170, 78, .34, 15) * .85 + band(nz(.34), 300, 1600) * np.exp(-t(.34) * 55) * .3,
        land=body(95, 46, .9, 5) * .85 + low(nz(.9), 300) * np.exp(-t(.9) * 14) * .35 + band(nz(.9), 900, 3200) * np.exp(-t(.9) * 60) * .16,
        click=band(nz(.07), 1800, 8000) * (np.exp(-t(.07) * 260) + .5 * np.roll(np.exp(-t(.07) * 260), int(.035 * SR)) * (t(.07) > .035)) * .7,
        strike=band(nz(.32), 700, 5200) * np.sin(np.pi * np.clip(t(.32) / .32, 0, 1)) ** 1.5 * .32,
        mark=band(nz(.42), 1200, 4800) * np.sin(np.pi * t(.42) / .42) * .16,
        done=np.pad(body(300, 210, .3, 20) * .5 + band(nz(.3), 1400, 5200) * (np.exp(-t(.3) * 210) + .7 * np.exp(-np.abs(t(.3) - .055) * 320)) * .4, (0, int(.1 * SR))),
        error=(np.sign(np.sin(2 * np.pi * 148 * t(.26))) * .5 + np.sin(2 * np.pi * 111 * t(.26))) * np.exp(-t(.26) * 9) * .22,
        crack=band(nz(.3), 500, 6000) * (np.exp(-t(.3) * 60) + .5 * np.exp(-np.abs(t(.3) - .06) * 160)) * .6 + body(190, 70, .3, 18) * .5,
        coin=(np.sin(2 * np.pi * 2093 * t(.3)) + .7 * np.sin(2 * np.pi * 3136 * t(.3)) + .3 * np.sin(2 * np.pi * 5274 * t(.3))) * np.exp(-t(.3) * 17) * .16,
        rise=np.sin(2 * np.pi * np.cumsum(180 + 260 * np.clip(t(.5) / .5, 0, 1) ** .7) / SR) * np.sin(np.pi * t(.5) / .5) ** .8 * .22,
    )
    w = lambda s, lo, hi: np.convolve(nz(s), np.ones(3) / 3, "same") * 0 + sweep(s, lo, hi)
    S["whoosh"], S["whoosh2"], S["sweep"] = w(.5, 350, 2400), w(.62, 250, 3600), w(.75, 500, 1900) * .7
    S["riser"] = sweep(1.6, 200, 3200, peak=.94) * .8
    S["swell"] = sweep(1.9, 90, 1400, peak=.55) * 1.1 + np.pad(body(80, 40, 1.4, 3.2), (int(.5 * SR), 0))[:int(1.9 * SR)] * .7
    S["pour"] = sum(np.roll(np.pad(S["tock"], (0, int(1.3 * SR) - len(S["tock"]))), int(x * SR)) * g for x, g in zip(np.sort(rng.uniform(0, 1.05, 26)), rng.uniform(.12, .4, 26)))
    return {k: np.stack([v, v], 1).astype("f4") for k, v in S.items()}


def sweep(s, lo, hi, peak=.5):
    """Air moving past: noise through a filter that opens and closes."""
    n = int(s * SR); x = nz(s); out = np.zeros(n); hop = 512; win = np.hanning(hop * 2)
    for i in range(0, n - hop * 2, hop):
        u = (i + hop) / n; k = 1 - abs(u - peak) / max(peak, 1 - peak); f = lo * (hi / lo) ** max(0, k)
        out[i:i + hop * 2] += band(x[i:i + hop * 2], f * .55, min(f * 1.6, 20000)) * win * max(0, k) ** 1.6
    return out / (np.abs(out).max() + 1e-6) * .34


def load(p):
    x, sr = sf.read(p, dtype="f4", always_2d=True)
    x = x[:, :2] if x.shape[1] > 1 else np.repeat(x, 2, 1)
    if sr != SR:
        g = np.gcd(sr, SR); x = resample_poly(x, SR // g, sr // g, axis=0).astype("f4")
    return x


def file_of(name, k):
    d = os.path.join(ROOT, "assets", "sfx", name)
    f = sorted(x for x in os.listdir(d) if x.endswith(".wav")) if os.path.isdir(d) else []
    return os.path.join(d, f[k % len(f)]) if f else None


def score(film, mdir, n):
    """One piece of music in three moods; it changes over where the chapters do."""
    y = np.zeros((n, 2), "f4"); cue = {}
    for c in ("low", "lift", "reckon"):
        p = os.path.join(mdir, c + ".wav")
        if not os.path.exists(p):  # the film has no music of its own (Kaggle was busy): the house score, made by our own free model
            p = os.path.join(ROOT, "reel", "music", c + ".ogg")
        if os.path.exists(p):
            x = load(p); cue[c] = x * (.1 / max(1e-4, float(np.sqrt((x ** 2).mean()))))
    if not cue:
        return y
    ch = film.get("chapters") or [dict(id="A", t=0)]; mood = film.get("score") or {}; seg = []
    for i, c in enumerate(ch):
        m = mood.get(c["id"], "lift"); m = m if m in cue else next(iter(cue)); end = ch[i + 1]["t"] if i + 1 < len(ch) else film["total"] + 1
        if seg and seg[-1][0] == m:
            seg[-1][2] = end
        else:
            seg.append([m, c["t"] if i else 0, end])
    pos = dict.fromkeys(cue, 0); f = int(1.6 * SR)
    for k, (m, a, b) in enumerate(seg):
        i, j = max(0, int(a * SR) - f // 2), min(n, int(b * SR) + f // 2); x = cue[m][int(.3 * SR):-int(.8 * SR)]; need = j - i; part = np.zeros((need, 2), "f4"); got = 0; xf = int(1.2 * SR)
        while got < need:
            take = x[pos[m] % len(x):][:need - got + xf].copy()
            if got and len(take) > xf and got >= xf:
                r = np.linspace(0, 1, xf, dtype="f4")[:, None]; part[got - xf:got] = part[got - xf:got] * (1 - r) + take[:xf] * r; take = take[xf:]; pos[m] += xf
            take = take[:need - got]; part[got:got + len(take)] = take; got += len(take); pos[m] += len(take)
            if len(take) == 0:
                pos[m] = 0
        if k:
            part[:f] *= np.linspace(0, 1, f, dtype="f4")[:, None] ** .7
        part[-f:] *= np.linspace(1, 0, f, dtype="f4")[:, None] ** .7
        y[i:j] += part
    return y


def mix(film_f, cues_f, voice_f, mdir, picture, out):
    film = json.load(open(film_f)); cues = json.load(open(cues_f)); total = film["total"]; n = int(total * SR)
    wk = os.path.splitext(out)[0] + "_voice.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", voice_f, "-af", "highpass=f=75,equalizer=f=230:t=q:w=1:g=-1.5,equalizer=f=3300:t=q:w=1.1:g=2,deesser=i=0.25,acompressor=threshold=-22dB:ratio=2.4:attack=10:release=150:makeup=3,alimiter=limit=0.85", "-ar", str(SR), "-ac", "2", wk], check=True)
    v = load(wk); V = np.zeros((n, 2), "f4"); j = int(film["lead"] * SR); v = v[:n - j]; V[j:j + len(v)] = v
    e = np.abs(V).max(1); w = int(.05 * SR); e = np.convolve(e, np.ones(w) / w, "same"); d = np.clip(e / .05, 0, 1); w = int(.3 * SR); h = np.hanning(w); d = np.clip(fftconvolve(d, h / h.sum(), "same"), 0, 1).astype("f4")
    M = score(film, mdir, n) * (db(-5.5) * (1 - .52 * d))[:, None]
    S = made(); X = np.zeros((n, 2), "f4"); last = {}; used = 0
    for c in sorted(cues, key=lambda c: c["t"]):
        name, t = c["name"], c["t"]
        if t < 0 or t > total - .05 or t - last.get(name, -9) < (.045 if name in ("pop", "tick", "coin") else .09):
            continue
        last[name] = t; used += 1; k = zlib.crc32(f"{name}{t:.2f}".encode())
        if name in S:
            q = S[name] * db(c.get("db", 0) - 7)
            r = 2 ** (((k % 5) - 2) / 24)  # the same sound is never exactly the same twice
            if name in ("pop", "tock", "tick", "coin", "block"):
                i = np.arange(0, len(q) - 1, r); q = np.stack([np.interp(i, np.arange(len(q)), q[:, x]) for x in (0, 1)], 1).astype("f4")
        else:
            real = dict(type="keyboard", keyboard="keyboard", paper="paper", boom="boom", night="night", city="city", crowd="crowd", room="room").get(name)
            p = file_of(real, k if real != "keyboard" else 0) if real else None
            if not p:
                continue
            q = load(p); s = next((s for s in film["shots"] if s["t0"] - .01 <= t < s["t1"]), None); L = (s["t1"] - t + .3) if s else 3
            L = min(L, 2.2) if name == "type" else L
            q = q[:int(L * SR)].copy(); q *= db(c.get("db", 0) - 4) * .12 / max(.02, float(np.sqrt((q ** 2).mean()))); f = min(len(q) // 3, int(.35 * SR)); q[-f:] *= np.linspace(1, 0, f, dtype="f4")[:, None]
            if name in ("night", "city", "crowd", "room"):
                q[:f] *= np.linspace(0, 1, f, dtype="f4")[:, None]
        x = c.get("x", 0); q = q * np.array([1 - max(0, x) * .6, 1 + min(0, x) * .6], "f4"); i = int(t * SR); q = q[:n - i]; X[i:i + len(q)] += q
    room = (rng.normal(0, 1, int(.5 * SR)) * np.exp(-np.arange(int(.5 * SR)) / SR * 11)).astype("f4"); room /= np.sqrt((room ** 2).sum()); wet = np.stack([fftconvolve(X[:, 0], room)[:n], fftconvolve(np.roll(X[:, 1], 211), room)[:n]], 1).astype("f4")
    X = (X + .13 * wet) * (1 - .25 * d)[:, None]
    A = V + M + X; f = int(1.4 * SR); A[-f:] *= np.linspace(1, 0, f, dtype="f4")[:, None] ** 1.4
    raw = os.path.splitext(out)[0] + "_mix.wav"; sf.write(raw, np.clip(A, -1.5, 1.5) / 1.5, SR, subtype="FLOAT")
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", raw, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr; m = json.loads(r[r.rindex("{"):r.rindex("}") + 1])
    af = f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", picture, "-i", raw, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", af, "-ar", str(SR), "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", out], check=True)
    sp = d > .5; vr = lambda a: 20 * np.log10(np.sqrt((a[sp] ** 2).mean()) + 1e-9)
    print(f"[sound] {used} sounds; under the voice: music {vr(M) - vr(V):.0f} dB, effects {vr(X) - vr(V):.0f} dB")


if __name__ == "__main__":
    mix(*sys.argv[1:7])
