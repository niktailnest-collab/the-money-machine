"""Assemble a sequence by the house rules, then send it through the gate. python3 identity/edit.py SEQ.json OUT.mp4 [--reuse]
SEQ: {"voice":wav,"lead":s,"music":{file,start,db,ride:[[s,db],..]},"shots":[{t0,t1,src,time,kind,label,start,speed,zoom,shift,strength,smooth,why}],"words":[{s,note,t0,t1}],"notes":[{s,t0,t1}],"sounds":[{file,at,db,pan}]}"""
import json, os, subprocess, sys, numpy as np, soundfile as sf
from PIL import Image, ImageDraw, ImageFont, ImageFilter
H_ = os.path.dirname(os.path.abspath(__file__)); I = json.load(open(H_ + "/identity.json")); Q = json.load(open(sys.argv[1])); OUT = sys.argv[2]; WK = os.path.splitext(OUT)[0] + "_work"; os.makedirs(WK, exist_ok=True); FPS = 24; W, H = Q.get("size", [1920, 1080]); F = H_ + "/mona-bold.ttf"; T = I["type"] if W > H else I["type"] | I["type_tall"]
sh = lambda *a: subprocess.run([str(x) for x in a], check=True); S = Q["shots"]
for w in Q.get("words", []) + Q.get("notes", []): w["s"] = w["s"].replace("...", "…").replace("'", "’")  # printed like print, not like a typewriter
for w in S + Q.get("words", []) + Q.get("notes", []): w["t0"], w["t1"] = round(w["t0"] * 24) / 24, round(w["t1"] * 24) / 24  # everything starts and ends on a whole frame: no label leaks over a cut
N = round(S[-1]["t1"] * FPS); fr = lambda t: round(t * FPS)
def make(a):
    i, s = a; o = f"{WK}/{i:03d}.mp4"; n = fr(s["t1"]) - fr(s["t0"]); src = s["src"]; k = f"{WK}/{i:03d}.key"; key = json.dumps([{x: s.get(x) for x in ("src", "time", "start", "speed", "zoom", "shift", "strength", "soft", "white", "smooth", "bias")}, n])
    if "--reuse" in sys.argv and os.path.exists(o) and os.path.exists(k) and open(k).read() == key and not s.get("redo"): return
    if s.get("smooth"):  # slow a short clip without stutter: new in-between frames
        m = f"{WK}/{i:03d}_slow.mp4"; sh("ffmpeg", "-v", "error", "-y", "-ss", s.get("start", 0), "-i", src, "-vf", f"setpts=PTS/{s['speed']},minterpolate=fps={FPS}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1,tpad=stop_mode=clone:stop_duration=1", "-an", "-c:v", "libx264", "-crf", 12, "-preset", "veryfast", "-pix_fmt", "yuv420p", m); src = m; s = s | dict(start=0, speed=1)
    sh(sys.executable, H_ + "/finish.py", src, o, "--time", s["time"], "--dur", n / FPS, "--start", s.get("start", 0), "--speed", s.get("speed", 1), "--zoom", s.get("zoom", "1:1"), "--shift", s.get("shift", "0:0"), "--strength", s.get("strength", .8), "--soft", s.get("soft", 0), "--white", s.get("white", 0), "--bias", s.get("bias", 0), "--size", f"{W}x{H}"); open(k, "w").write(key)
from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(int(os.environ.get("SHOTS_AT_ONCE", 2))) as ex: list(ex.map(make, enumerate(S)))
if "--shots" in sys.argv: raise SystemExit(0)  # only the finished shots (studio/doc_cut.py balances them first)
open(WK + "/l.txt", "w").write("".join(f"file '{i:03d}.mp4'\n" for i in range(len(S)))); sh("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", 0, "-i", WK + "/l.txt", "-c", "copy", WK + "/pic.mp4")
# ---- words: one place, two sizes, one way in
fb, fs = ImageFont.truetype(F, T["statement_px"]), ImageFont.truetype(F, T["note_px"]); E = []
def under(t0, t1, box):
    """How bright the picture is behind the words: ink on bright, white on dark."""
    x0, y0, x1, y1 = box; o = []; dk = []; br = []
    for t in np.linspace(t0 + .15, t1 - .15, 4):
        b = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", WK + "/pic.mp4", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout; b = np.frombuffer(b, "u1").reshape(H, W)[y0:y1, x0:x1]; o.append(b.mean()); dk.append(np.percentile(b, 15)); br.append(np.percentile(b, 85))
    lin = lambda v: ((v / 255 + .055) / 1.055) ** 2.4; rd_ = lambda ink: min(((1.05 / (lin(v * .8) + .05)) if not ink else (lin(v) + .05) / (lin(27) + .05)) for v in (dk if ink else br)); ink = rd_(True) > rd_(False) and min(dk) > 112; wide = [(1.05 / (lin(v * .8) + .05)) if not ink else (lin(v) + .05) / (lin(27) + .05) for v in o]; global CON; CON = round(min(wide), 1)  # .8: the soft shade under white words
    return "#1a1b1d" if ink else "#ffffff"
def layer(draw, col="#ffffff", more=0):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sd = Image.new("L", (W, H), 0); draw(ImageDraw.Draw(im), col); d2 = ImageDraw.Draw(sd); draw(d2, 255); k = (0 if col != "#ffffff" else 1) * np.array(sd.filter(ImageFilter.GaussianBlur(26))).astype("f4") / 255 * (.62 + .5 * more) + (0 if col != "#ffffff" else 1) * np.array(sd.filter(ImageFilter.GaussianBlur(5))).astype("f4") / 255 * .22; a = np.array(im).astype("f4") / 255; al, k = a[..., 3], np.clip(k, 0, .88 if more else .7); yy, xx = np.nonzero((al > 0) | (k > .004)); y0, y1, x0, x1 = max(0, yy.min() - T["rise_px"] - 1), min(H, yy.max() + T["rise_px"] + 2), xx.min(), xx.max() + 1; return a[y0:y1, x0:x1, :3], al[y0:y1, x0:x1], k[y0:y1, x0:x1], (y0, y1, x0, x1)
L = []
for w in Q.get("words", []):
    ls = w["s"].split("|"); fb = ImageFont.truetype(F, T["statement_px"]); fb = ImageFont.truetype(F, int(T["statement_px"] * min(1, (W - 2 * T["left_px"]) / max(fb.getlength(l) for l in ls)))); lh = T["statement_px"] * 1.02; y0 = H - T["statement_bottom_px"] - lh * (len(ls) - 1)
    L.append((w["t0"], w["t1"], layer(lambda d, c: [d.text((T["left_px"] - 6, y0 + i * lh), l, font=fb, fill=c, anchor="ls") for i, l in enumerate(ls)], under(w["t0"], w["t1"], (T["left_px"], int(y0 - T["statement_px"] * .8), T["left_px"] + int(max(fb.getlength(l) for l in ls)), H - T["statement_bottom_px"] + 10)), w.get("shade", 0)))); E.append(dict(contrast=CON * (1.6 if w.get("shade") else 1), s=w["s"].replace("|", " "), t0=w["t0"], t1=w["t1"], px=T["statement_px"]))
for w in [w for w in Q.get("notes", []) if w.get("plate")]:  # on a strip of its own: the picture behind is full of words
    x, y, n = T["left_px"], H - T["note_bottom_px"], fs.getlength(w["s"])
    L.append((w["t0"], w["t1"], layer(lambda d, c: (d.rounded_rectangle((x - 18, y - T["note_px"] - 8, x + n + 18, y + 20), 8, fill=255 if c == 255 else "#f3efe8"), d.text((x, y), w["s"], font=fs, fill=255 if c == 255 else "#1a1b1d", anchor="ls")), "#1a1b1d", 0))); E.append(dict(contrast=15., s=w["s"], t0=w["t0"], t1=w["t1"], px=T["note_px"]))
for w in [w for w in Q.get("notes", []) if not w.get("plate")]: L.append((w["t0"], w["t1"], layer(lambda d, c: d.text((T["left_px"], H - T["note_bottom_px"]), w["s"], font=fs, fill=c, anchor="ls"), under(w["t0"], w["t1"], (T["left_px"], H - T["note_bottom_px"] - 30, T["left_px"] + 640, H - T["note_bottom_px"] + 8)), w.get("shade", 0)))); E.append(dict(contrast=CON * (1.6 if w.get("shade") else 1), s=w["s"], t0=w["t0"], t1=w["t1"], px=T["note_px"]))
for s in S:
    if s.get("label"): L.append((s["t0"], s["t1"], layer(lambda d, c: d.text((W - T["left_px"], H - T["note_bottom_px"]), s["label"], font=fs, fill=c, anchor="rs"), under(s["t0"], s["t1"], (W - T["left_px"] - 300, H - T["note_bottom_px"] - 30, W - T["left_px"], H - T["note_bottom_px"] + 8))), 1)); E.append(dict(contrast=CON, s=s["label"], t0=s["t0"], t1=s["t1"], px=T["note_px"]))
r = subprocess.Popen(["ffmpeg", "-v", "error", "-i", WK + "/pic.mp4", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE); e = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "17", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-g", "48", WK + "/titled.mp4"], stdin=subprocess.PIPE); fi = Q.get("fade_in", .5)
for k in range(N):
    b = r.stdout.read(W * H * 3)
    if len(b) < W * H * 3: raise SystemExit(f"picture ends at frame {k} of {N}")
    t = k / FPS; on = [(l, min(1, (t - l[0]) * FPS / T["in_frames"], 1 if len(l) > 3 else (l[1] - t) * FPS / 6)) for l in L if l[0] <= t < l[1]]; a = None
    dim = min(1, (t + .02) / fi) * min(1, max(0, (N / FPS - t) / Q.get("fade_out", .8)))
    if on or dim < 1:
        F_ = np.frombuffer(b, "u1").reshape(H, W, 3).copy()
        for l, u in on:
            if len(l) > 3: u = 1
            u = max(0, u); u = 1 - (1 - u) ** 3; c, m, k_, (y0, y1, x0, x1) = l[2]; dy = round((1 - u) * T["rise_px"]) if len(l) == 3 and t - l[0] < 1 else 0; m2 = (np.roll(m, dy, 0) if dy else m) * (.72 if len(l) > 3 else 1)
            a = F_[y0:y1, x0:x1].astype("f4") / 255 * (1 - (k_ * u)[..., None]); a = a * (1 - (m2 * u)[..., None]) + (np.roll(c, dy, 0) if dy else c) * (m2 * u)[..., None]; F_[y0:y1, x0:x1] = (np.clip(a, 0, 1) * 255 + .5).astype("u1")
        b = (F_.astype("f4") * dim).astype("u1").tobytes() if dim < 1 else F_.tobytes()
    e.stdin.write(b)
e.stdin.close(); e.wait()
# ---- sound
SR = 48000; M = np.zeros((int(N / FPS * SR) + SR, 2), "f4")
def load(f): sh("ffmpeg", "-v", "error", "-y", "-i", f, "-ar", SR, "-ac", 2, WK + "/t.wav"); return sf.read(WK + "/t.wav", dtype="f4")[0]
sh("ffmpeg", "-v", "error", "-y", "-i", Q["voice"], "-af", "highpass=f=70,equalizer=f=240:t=q:w=1:g=-1.5,equalizer=f=3400:t=q:w=1.2:g=1.8,acompressor=threshold=-22dB:ratio=2.2:attack=12:release=160:makeup=3,alimiter=limit=0.8", "-ar", SR, "-ac", 2, WK + "/v.wav"); v = sf.read(WK + "/v.wav", dtype="f4")[0]; 
for a_, b_ in sorted(Q.get("voice_cuts", []), reverse=True):  # a pause that outstays its welcome is shortened, with a soft join
    a_, b_, f = int(a_ * SR), int(b_ * SR), int(.03 * SR); w_ = np.linspace(0, 1, f)[:, None]; v = np.concatenate([v[:a_], v[a_:a_ + f] * (1 - w_) + v[b_:b_ + f] * w_, v[b_ + f:]])
j = int(Q["lead"] * SR); v = v[: int(Q.get("voice_end", 1e9) * SR)]; f = int(.12 * SR); v[-f:] *= np.linspace(1, 0, f)[:, None]; v = v[: len(M) - j]; V = np.zeros_like(M); V[j:j + len(v)] = v
env = np.abs(V).max(1); n = int(.05 * SR); env = np.convolve(env, np.ones(n) / n, "same"); d = np.clip(env / .06, 0, 1); n = int(.35 * SR); d = np.convolve(d, np.hanning(n) / np.hanning(n).sum(), "same")
m = load(Q["music"]["file"])[int(Q["music"].get("start", 0) * SR):][: len(M)]; g = 10 ** (Q["music"]["db"] / 20); mm = np.zeros_like(M); mm[: len(m)] = m; rd = Q["music"].get("ride") or [[0, 0]]; g = g * 10 ** (np.interp(np.arange(len(M)) / SR, [p[0] for p in rd], [p[1] for p in rd]) / 20); mm *= (g * (1 - .5 * d))[:, None]; M += mm + V
rng = np.random.default_rng(2); t_ = rng.normal(0, 1, len(M)); t_ = np.convolve(t_, np.ones(90) / 90, "same"); M += (t_ * 10 ** (-52 / 20) / t_.std())[:, None]  # the room itself, barely there
SFX = {}
for x in Q.get("sounds", []): q = SFX.setdefault(x["file"], None) if SFX.get(x["file"]) is not None else SFX.__setitem__(x["file"], load(x["file"])) or SFX[x["file"]]; q = q * 10 ** (x["db"] / 20); q = q[: int(x.get("len", 99) * SR)]; k = int(x["at"] * SR); q = q[: max(0, len(M) - k)]; p = x.get("pan", 0); M[k:k + len(q)] += q * np.float32([1 - max(0, p), 1 + min(0, p)])
M = M[: int(N / FPS * SR)]; f = int(1.0 * SR); M[-f:] *= np.linspace(1, 0, f)[:, None] ** 1.5; sf.write(WK + "/mix.wav", M, SR)
sh("ffmpeg", "-v", "error", "-y", "-i", WK + "/titled.mp4", "-i", WK + "/mix.wav", "-c:v", "copy", "-af", f"loudnorm=I={I['sound']['lufs']}:TP=-1.5:LRA=11", "-ar", SR, "-c:a", "aac", "-b:a", "256k", "-shortest", "-movflags", "+faststart", OUT); json.dump(dict(size=[W, H], shots=[{k: s.get(k) for k in ("t0", "t1", "time", "kind", "label", "why", "look", "tint")} for s in S], words=E), open(WK + "/edit.json", "w"), indent=1); print("assembled", OUT)
