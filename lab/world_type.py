"""Words that live inside licensed footage: tracked to the scene, hidden by whatever stands in front, lit by the same light.
python3 lab/world_type.py SPEC.json OUT.mp4 [--at seconds,..]   SPEC: clip, start, dur, matte (cut-out model or null), track (box), words[], dim, grade"""
import json, os, subprocess, sys
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
W, H, FPS = 1920, 1080, 24; FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../identity/mona-bold.ttf"); MODEL = os.environ.get("MATTE", "/tmp/w/mod/isnet-general-use.onnx"); _s = None

def frames(p, start, dur, speed=1.0):
    n = int(round(dur * FPS)); c = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", str(start), "-i", p, "-vf", f"setpts=PTS/{speed},fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}", "-frames:v", str(n), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    for _ in range(n):
        b = c.stdout.read(W * H * 3)
        if len(b) < W * H * 3: break
        yield np.frombuffer(b, "u1").reshape(H, W, 3).copy()
def matte(im):
    global _s
    if _s is None: import onnxruntime as ort; _s = ort.InferenceSession(MODEL)
    x = cv2.resize(im[:, :, ::-1], (1024, 1024), interpolation=cv2.INTER_AREA).astype("f4") / 255 - .5
    return cv2.resize(np.clip(_s.run(None, {_s.get_inputs()[0].name: x.transpose(2, 0, 1)[None]})[0][0, 0], 0, 1), (W, H))
def layer(w):
    f = ImageFont.truetype(FONT, w["size"]); im = Image.new("L", (W, H), 0); d = ImageDraw.Draw(im); x = w["x"]
    if w.get("track_px"): 
        for ch in w["s"]: d.text((x, w["y"]), ch, font=f, fill=255, anchor="ls"); x += f.getlength(ch) + w["track_px"]
    else: d.text((x, w["y"]), w["s"], font=f, fill=255, anchor=w.get("anchor", "ls"))
    a = np.array(im); a = cv2.warpPerspective(a, np.float32(w["H"]), (W, H)) if w.get("H") else a; return cv2.GaussianBlur(a, (0, 0), w.get("soft", .8)).astype("f4") / 255
class Track:
    """Follows a patch of the scene from the first frame (similarity transform, features re-found when they run low)."""
    def __init__(s, g, polys, kind="sim"): s.m = np.zeros((H, W), "u1"); [cv2.fillPoly(s.m, [np.int32(q)], 255) for q in polys]; s.g = g; s.M = np.eye(3, dtype="f4"); s.p = cv2.goodFeaturesToTrack(g, 500, .01, 9, mask=s.m); s.kind = kind
    def step(s, g):
        q, ok, _ = cv2.calcOpticalFlowPyrLK(s.g, g, s.p, None, winSize=(27, 27), maxLevel=4); k = ok.ravel() == 1; A = cv2.estimateAffinePartial2D(s.p[k], q[k], ransacReprojThreshold=1.2)[0]
        if A is not None: s.M = np.vstack([A, [0, 0, 1]]).astype("f4") @ s.M
        s.g = g; s.p = q[k].reshape(-1, 1, 2)
        if len(s.p) < 150: s.p = cv2.goodFeaturesToTrack(g, 500, .01, 9, mask=cv2.warpPerspective(s.m, s.M, (W, H)))
        return s.M
ease = lambda u: 1 - (1 - min(1, max(0, u))) ** 4
def hexc(c): c = c.lstrip("#"); return np.float32([int(c[i:i + 2], 16) / 255 for i in (4, 2, 0)])

def main(sp, out, at=None):
    F = frames(sp["clip"], sp["start"], sp["dur"], sp.get("speed", 1)); L = [layer(w) for w in sp["words"]]; T = None; O = []; wm = None
    enc = None if at else subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "13", "-preset", "fast", "-g", "12", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    yy, xx = np.mgrid[0:H, 0:W].astype("f4"); vig = 1 - .30 * np.clip(((xx / W - .5) ** 2 * 1.5 + (yy / H - .5) ** 2 * 1.5), 0, 1)[..., None]
    for i, im in enumerate(F):
        t = i / FPS; g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        if T is None: T = Track(g, [sp["track"]]); O = [(np.float32(o), Track(g, [o])) for o in sp.get("front", [])]
        else: T.step(g); [o[1].step(g) for o in O]
        if at is not None and not any(abs(t - a) < .5 / FPS for a in at): continue
        a = im.astype("f4") / 255; m = np.zeros((H, W), "f4")
        if sp.get("matte") and (i % 2 == 0 or wm is None or at): m = matte(im); m = m if wm is None or at else .75 * m + .25 * wm; wm = m
        elif sp.get("matte"): m = wm
        for poly, tr in O: q = cv2.perspectiveTransform(poly.reshape(-1, 1, 2), tr.M); b = np.zeros((H, W), "u1"); cv2.fillPoly(b, [np.int32(q)], 255, cv2.LINE_AA); m = np.maximum(m, cv2.GaussianBlur(b, (0, 0), 1).astype("f4") / 255)
        if sp.get("dim"):  # calm the background so the words carry
            d = sp["dim"] * ease((t - sp.get("dim_at", 0)) / .8); a = a * (1 - d * (1 - m))[..., None]
        for w, l in zip(sp["words"], L):
            u = (t - w["t"]) / w.get("rise", .55)
            if u <= 0 or t > w.get("out", 1e9) + .25: continue
            e = ease(u); D = np.float32([[1, 0, 0], [0, 1, (1 - e) * w.get("lift", 46)], [0, 0, 1]]); x = cv2.warpPerspective(l, T.M @ D, (W, H), flags=cv2.INTER_CUBIC) * min(1, u * 2.2) * (1 - min(1, max(0, (t - w.get("out", 1e9)) / .25))); c = hexc(w.get("color", "#ffffff"))
            vis = (1 - m)
            if w.get("ink"):  # printed on a bright surface: darkens it, keeps its shine and shadows
                k = np.clip((a.mean(2) - w.get("floor", .3)) / .14, 0, 1) * vis * x * w["ink"]; a = a * (1 - k[..., None] * (1 - c))
            else:
                if w.get("glow"): gl = cv2.resize(cv2.GaussianBlur(cv2.resize(x, (W // 4, H // 4), interpolation=cv2.INTER_AREA), (0, 0), 14), (W, H)); a = a + (gl * w["glow"] * (1 - .75 * m))[..., None] * c
                k = (x * vis * w.get("alpha", .97))[..., None]; a = a * (1 - k) + c * k
        a = np.clip(a * vig * sp.get("gain", 1.0), 0, 1); a = a ** sp.get("gamma", 1.0); a = a * np.float32(sp.get("tint", [1, 1, 1])); a = a + (np.random.default_rng(i).normal(0, .011, (H // 2, W // 2)).repeat(2, 0).repeat(2, 1)[..., None]).astype("f4"); b = (np.clip(a, 0, 1) * 255).astype("u1")
        if at is not None: cv2.imwrite(f"{out}_{t:.1f}.jpg", b, [1, 90])
        else: enc.stdin.write(b.tobytes())
    if enc: enc.stdin.close(); enc.wait()
if __name__ == "__main__":
    main(json.load(open(sys.argv[1])), sys.argv[2], [float(x) for x in sys.argv[4].split(",")] if len(sys.argv) > 4 else None)
