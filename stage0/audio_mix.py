"""Original music + sound effects, synthesised in code (so no licence issues),
mixed under the dialogue with ducking.

Output: mix.wav (48 kHz stereo). Final loudness (-14 LUFS) is set by FFmpeg loudnorm.
"""
import json
import os
import sys

import numpy as np
import soundfile as sf

SR = 48000
rng = np.random.default_rng(42)


def note_hz(n):  # MIDI note number -> Hz
    return 440.0 * 2 ** ((n - 69) / 12)


def env_adsr(n, a, d, s, r):
    a, d, r = int(a * SR), int(d * SR), int(r * SR)
    sus = max(0, n - a - d - r)
    return np.concatenate([np.linspace(0, 1, a, endpoint=False),
                           np.linspace(1, s, d, endpoint=False),
                           np.full(sus, s), np.linspace(s, 0, r)])[:n]


def pad_chord(notes, dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for m in notes:
        f = note_hz(m)
        for det in (-0.12, 0.0, 0.12):
            ff = f * 2 ** (det / 12)
            out += np.sin(2 * np.pi * ff * t) + 0.25 * np.sin(4 * np.pi * ff * t + 0.3)
    out *= env_adsr(n, 0.6, 0.4, 0.8, 0.8)
    return out / (len(notes) * 3)


def pluck(midi, dur, bright=0.5):
    f = note_hz(midi)
    n = int(dur * SR)
    period = int(SR / f)
    buf = rng.uniform(-1, 1, period)
    out = np.zeros(n)
    for i in range(n):
        out[i] = buf[i % period]
        buf[i % period] = 0.5 * (buf[i % period] + buf[(i + 1) % period]) * (0.996 - 0.004 * (1 - bright))
    return out * env_adsr(n, 0.002, 0.1, 0.6, 0.2)


def soft_tick(dur=0.08):
    n = int(dur * SR)
    noise = rng.normal(0, 1, n)
    noise = np.diff(noise, prepend=0)  # high-passed
    return noise * np.exp(-np.arange(n) / (0.012 * SR)) * 0.25


def soft_kick(dur=0.3):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 110 * np.exp(-t * 18) + 45
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9) * 0.7


def lowpass(x, cutoff):
    a = np.exp(-2 * np.pi * cutoff / SR)
    y = np.zeros_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc = (1 - a) * x[i] + a * acc
        y[i] = acc
    return y


def music(total):
    bpm = 92
    beat = 60 / bpm
    bar = 4 * beat
    # Cmaj9 - Am7 - Fmaj7 - G6sus  (warm, curious, optimistic)
    prog = [[48, 55, 59, 62, 64], [45, 52, 55, 60, 64], [41, 48, 52, 57, 64], [43, 50, 55, 59, 62]]
    arp_pat = [0, 2, 3, 4, 3, 2, 1, 2]
    n = int(total * SR) + SR * 2
    L = np.zeros(n)
    R = np.zeros(n)
    t = 0.0
    k = 0
    while t < total + 1:
        chord = prog[k % 4]
        s = int(t * SR)
        p = pad_chord(chord, bar + 0.8)
        e = min(n, s + len(p))
        if e <= s:
            break
        L[s:e] += p[:e - s] * 0.55
        R[s:e] += p[:e - s] * 0.55
        for j, idx in enumerate(arp_pat):
            st = int((t + j * beat / 2) * SR)
            pl = pluck(chord[idx] + 12, beat * 0.9, 0.6)
            pan = 0.35 + 0.3 * (j % 2)
            e2 = min(n, st + len(pl))
            if e2 <= st:
                continue
            L[st:e2] += pl[:e2 - st] * (1 - pan) * 0.5
            R[st:e2] += pl[:e2 - st] * pan * 0.5
        for j in range(4):
            st = int((t + j * beat) * SR)
            if j % 2 == 0:
                kk = soft_kick()
                e3 = min(n, st + len(kk))
                if e3 <= st:
                    continue
                L[st:e3] += kk[:e3 - st] * 0.35
                R[st:e3] += kk[:e3 - st] * 0.35
            tk = soft_tick()
            st2 = int((t + j * beat + beat / 2) * SR)
            e4 = min(n, st2 + len(tk))
            if e4 <= st2:
                continue
            L[st2:e4] += tk[:e4 - st2] * 0.5
            R[st2:e4] += tk[:e4 - st2] * 0.4
        t += bar
        k += 1
    m = np.stack([L, R], 1)[: int(total * SR)]
    # fade in/out
    fi, fo = int(0.8 * SR), int(1.6 * SR)
    m[:fi] *= np.linspace(0, 1, fi)[:, None]
    m[-fo:] *= np.linspace(1, 0, fo)[:, None]
    return m / (np.abs(m).max() + 1e-9)


def whoosh(dur=0.7):
    n = int(dur * SR)
    noise = rng.normal(0, 1, n)
    t = np.linspace(0, 1, n)
    out = lowpass(noise, 1200) * np.sin(np.pi * t) ** 2
    return out / (np.abs(out).max() + 1e-9) * 0.5


def paper(dur=0.45):
    n = int(dur * SR)
    out = np.zeros(n)
    for _ in range(9):
        st = rng.integers(0, n - 2000)
        ln = rng.integers(800, 2500)
        out[st:st + ln] += np.diff(rng.normal(0, 1, ln + 1)) * np.hanning(ln)
    return out / (np.abs(out).max() + 1e-9) * 0.35


def room_tone(total):
    n = int(total * SR)
    x = lowpass(rng.normal(0, 1, n), 300)
    return x / (np.abs(x).max() + 1e-9) * 0.03


def main(voice_wav, timeline_json, out_wav, sfx_json=None):
    tl = json.load(open(timeline_json))
    v, vsr = sf.read(voice_wav)
    # resample voice 24k -> 48k (linear is fine for speech at 2x)
    idx = np.arange(int(len(v) * SR / vsr)) * vsr / SR
    v = np.interp(idx, np.arange(len(v)), v)
    total = len(v) / SR
    mus = music(total)
    # ducking envelope: music lower while someone speaks
    duck = np.full(len(v), 0.30)
    for ln in tl["lines"]:
        a, b = int((ln["start"] - 0.15) * SR), int((ln["end"] + 0.2) * SR)
        duck[max(0, a):min(len(v), b)] = 0.12
    k = int(0.25 * SR)
    duck = np.convolve(duck, np.ones(k) / k, mode="same")
    mix = mus[: len(v)] * duck[:, None]
    mix += np.stack([v, v], 1)
    mix += room_tone(total)[:, None]
    if sfx_json and os.path.exists(sfx_json):
        for ev in json.load(open(sfx_json)):
            snd = whoosh() if ev["kind"] == "whoosh" else paper()
            st = int(ev["t"] * SR)
            e = min(len(mix), st + len(snd))
            mix[st:e] += snd[: e - st, None] * ev.get("gain", 0.25)
    mix = np.clip(mix, -0.98, 0.98)
    sf.write(out_wav, mix.astype(np.float32), SR)
    print(f"[audio] mixed {total:.1f}s -> {out_wav}")


if __name__ == "__main__":
    main(*sys.argv[1:])
