"""Every shot, whatever made it, leaves through this door: same exposure and colour for its time of day, same film curve, same grain, same softness.
python3 identity/finish.py IN OUT.mp4 --time dawn|morning|evening [--start s --dur s --speed x --zoom a:b --shift x0:x1 --crop k]"""
import argparse, json, os, subprocess, cv2, numpy as np
P = argparse.ArgumentParser(); P.add_argument("src"); P.add_argument("out"); P.add_argument("--time", required=True); P.add_argument("--start", type=float, default=0); P.add_argument("--dur", type=float, required=True); P.add_argument("--speed", type=float, default=1); P.add_argument("--zoom", default="1:1"); P.add_argument("--shift", default="0:0"); P.add_argument("--strength", type=float, default=.8); P.add_argument("--soft", type=float, default=0); P.add_argument("--white", type=float, default=0, help="a real page fills the shot: stretch so its paper reaches this lightness"); P.add_argument("--bias", type=float, default=0, help="lighter or darker than the house level, to sit well beside its neighbours"); P.add_argument("--size", default="1920x1080"); A = P.parse_args()
I = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "identity.json"))); T = dict(I["light"][A.time]); T["L"] += A.bias; (W, H), FPS = map(int, A.size.split("x")), 24; n = round(A.dur * FPS)
def read(start, count, step=1):
    c = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", str(start), "-i", A.src, "-vf", f"setpts=PTS/{A.speed},fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H}", "-frames:v", str(count), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    while True:
        b = c.stdout.read(W * H * 3)
        if len(b) < W * H * 3: break
        yield np.frombuffer(b, "u1").reshape(H, W, 3)
lab = lambda f: cv2.cvtColor(f, cv2.COLOR_BGR2LAB)
# one correction for the whole shot, measured on a few frames, so nothing pulses
S = [lab(cv2.resize(f, (W // 6, H // 6), interpolation=cv2.INTER_AREA).astype("f4") / 255) for i, f in enumerate(read(A.start, n)) if i % 12 == 0]; S = np.stack(S); m = S.reshape(-1, 3).mean(0); k = A.strength
gam = np.log(np.clip((m[0] + (T["L"] - m[0]) * k) / 100, .05, .95)) / np.log(np.clip(m[0] / 100, .05, .95)); da, db = np.clip((T["a"] - m[1]) * k, -9, 9), np.clip((T["b"] - m[2]) * k, -12, 12); print(f"{os.path.basename(A.src)}: light {m[0]:.0f} colour {m[1]:.0f},{m[2]:.0f} -> gamma {gam:.2f}, shift {da:+.1f},{db:+.1f}")
top = float(np.percentile(S[..., 0], 99.5)); gain = min(1.2, A.white / top) if A.white else 1
x = np.linspace(0, 100, 1024).astype("f4"); y = 100 * (x / 100) ** gam; y = y + 6.5 * np.sin((y / 100 - .5) * 2 * np.pi) * .62; y = 3.2 + y * (97.2 - 3.2) / 100; y = np.minimum(98.5, y * gain)  # lift the blacks a touch, roll the whites
enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "14", "-preset", "veryfast", "-g", "12", "-pix_fmt", "yuv420p", A.out], stdin=subprocess.PIPE)
yy, xx = np.mgrid[0:H, 0:W].astype("f4"); vig = (1 - .20 * np.clip((xx / W - .5) ** 2 * 1.7 + (yy / H - .5) ** 2 * 1.7, 0, 1))[..., None]; z0, z1 = map(float, A.zoom.split(":")); s0, s1 = map(float, A.shift.split(":")); rng = np.random.default_rng(1); G = [cv2.GaussianBlur(rng.normal(0, 1, (H + 64, W + 64)).astype("f4"), (0, 0), .85) for _ in range(5)]; cnt = 0; mx = I["colour"]["max_chroma"]
for i, f in enumerate(read(A.start, n)):
    u = i / max(1, n - 1); z = z0 + (z1 - z0) * u
    if z != 1 or s0 or s1: f = cv2.warpAffine(f, np.float32([[z, 0, W / 2 * (1 - z) - (s0 + (s1 - s0) * u)], [0, z, H / 2 * (1 - z)]]), (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    g = f.astype("f4") / 255
    if A.soft: g = cv2.GaussianBlur(g, (0, 0), A.soft)
    q = lab(g); L = q[..., 0]; a = q[..., 1] + da; b = q[..., 2] + db; L2 = np.interp(L, x, y).astype("f4"); c = np.sqrt(a * a + b * b) + 1e-3; hue = np.arctan2(b, a); org = np.exp(-((hue - .82) / .42) ** 2)  # the accent keeps its strength, everything else is calmed
    c2 = np.where(c > mx * .55, mx * .55 + (mx * .45) * np.tanh((c - mx * .55) / (mx * .9)), c) * (1 - org) * .90 + c * org * 1.0; r = c2 / c; sh = np.clip((45 - L2) / 45, 0, 1); hi = np.clip((L2 - 60) / 40, 0, 1); a = a * r - .8 * sh + .5 * hi; b = b * r - 2.0 * sh + 2.2 * hi
    o = cv2.cvtColor(np.dstack([L2, a, b]).astype("f4"), cv2.COLOR_LAB2BGR); s = cv2.resize(o, (W // 4, H // 4), interpolation=cv2.INTER_AREA); gl = cv2.resize(cv2.GaussianBlur(np.clip(s - .72, 0, 1), (0, 0), 9), (W, H)); o = o * vig + gl * np.float32([.16, .22, .34])
    j, dx, dy = i % 5, (i * 17) % 64, (i * 29) % 64; o = o + (G[j][dy:dy + H, dx:dx + W] * .017)[..., None] * (1.15 - np.clip(o.mean(2), 0, 1))[..., None]; enc.stdin.write((np.clip(o, 0, 1) * 255).astype("u1").tobytes()); cnt += 1
enc.stdin.close(); enc.wait()
if cnt < n - 1: raise SystemExit(f"{A.src}: only {cnt} of {n} frames")
