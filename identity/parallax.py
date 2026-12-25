"""A still becomes a real camera move: near things slide further than far things, using a depth map.
python3 identity/parallax.py IMG DEPTH OUT.mp4 DUR '{"x":[-1,1],"y":[0,0],"z":[1.04,1.12],"amp":38}' [--at t]"""
import json, subprocess, sys
import cv2, numpy as np
W, H, FPS = 1920, 1080, 24
def fit(im): h, w = im.shape[:2]; k = max(W / w, H / h) * 1.06; im = cv2.resize(im, (round(w * k), round(h * k)), interpolation=cv2.INTER_LANCZOS4); y, x = (im.shape[0] - H) // 2, (im.shape[1] - W) // 2; return im, x, y
def main(img, dep, out, dur, k, at=None):
    global W, H
    W, H = k.get("size", [1920, 1080])
    im, ox, oy = fit(cv2.imread(img)); d = cv2.imread(dep, 0); d = cv2.resize(d, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_CUBIC).astype("f4"); lo, hi = np.percentile(d, (1, 99)); d = np.clip((d - lo) / (hi - lo), 0, 1)
    if k.get("flat"): d[:] = k.get("focus", .45)
    d = cv2.GaussianBlur(cv2.dilate(d, np.ones((13, 13))), (0, 0), 5)  # grow near objects a little so their edges stay whole
    im = im.astype("f4"); sharp = im + .35 * (im - cv2.GaussianBlur(im, (0, 0), 1.6)); im = np.clip(sharp, 0, 255).astype("u1"); n = round(dur * FPS); yy, xx = np.mgrid[0:H, 0:W].astype("f4"); amp = k.get("amp", 34); f0 = k.get("focus", .45)
    x0, x1 = k.get("x", [-1, 1]); y0, y1 = k.get("y", [0, 0]); z0, z1 = k.get("z", [1.03, 1.10]); vig = 1 - .34 * np.clip((xx / W - .5) ** 2 * 1.6 + (yy / H - .5) ** 2 * 1.6, 0, 1)
    pulse = None
    if k.get("pulse"):  # bright windows flash the accent one after another, like payments arriving
        n_, lab_, st_, _ = cv2.connectedComponentsWithStats(cv2.morphologyEx((im.min(2) > 150).astype("u1"), cv2.MORPH_CLOSE, np.ones((25, 25)))); ids = [j for j in range(1, n_) if st_[j, 4] > 6000]; ids = list(np.random.default_rng(3).permutation(ids)); pulse = [(st_[j][:4], k["pulse"]["t"] + q * k["pulse"]["dur"] / max(1, len(ids))) for q, j in enumerate(ids)]; col = np.float32(k["pulse"].get("bgr", [30, 110, 255])); print("windows", len(ids))
    base = im
    L = None
    if k.get("layers"):  # the figure is lifted off, the wall behind it is painted in, and the two slide separately: no ghost edges
        import onnxruntime as ort; S_ = ort.InferenceSession("/tmp/w/mod/isnet-general-use.onnx"); q = cv2.resize(im[:, :, ::-1], (1024, 1024), interpolation=cv2.INTER_AREA).astype("f4") / 255 - .5
        M = cv2.resize(np.clip(S_.run(None, {S_.get_inputs()[0].name: q.transpose(2, 0, 1)[None]})[0][0, 0], 0, 1), (im.shape[1], im.shape[0])); hole = cv2.dilate((M > .04).astype("u1"), np.ones((9, 9))); sm = cv2.resize(im, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA); h4 = cv2.dilate(cv2.resize(hole, (sm.shape[1], sm.shape[0]), interpolation=cv2.INTER_NEAREST), np.ones((3, 3)))
        fill = cv2.resize(cv2.inpaint(sm, h4, 4, cv2.INPAINT_TELEA), (im.shape[1], im.shape[0]), interpolation=cv2.INTER_CUBIC); hf = cv2.GaussianBlur(hole.astype("f4"), (0, 0), 2)[..., None]; L = ((im * (1 - hf) + fill * hf).astype("u1"), M.astype("f4"), im.copy())
    enc = None if at is not None else subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "13", "-preset", "fast", "-g", "12", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for i in range(n):
        if at is not None and abs(i / FPS - at) > .5 / FPS: continue
        u = i / max(1, n - 1); u = u * u * (3 - 2 * u) * .5 + u * .5; cx, cy, z = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, z0 + (z1 - z0) * u
        bx, by = (xx - W / 2) / z + W / 2 + ox, (yy - H / 2) / z + H / 2 + oy; mx, my = bx, by
        mx, my = mx.astype("f4"), my.astype("f4")
        for _ in range(3):  # find which source pixel lands here
            q = cv2.remap(d, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) - f0; r = 1 / (1 + .10 * (z - z0) * 6 * q); mx = (bx - W / 2 - ox) * r + W / 2 + ox + q * amp * cx; my = (by - H / 2 - oy) * r + H / 2 + oy + q * amp * cy; mx, my = mx.astype("f4"), my.astype("f4")
        if pulse:
            im = base.copy()
            for (X, Y, w_, h_), t0 in pulse:
                v = np.clip((i / FPS - t0) / .08, 0, 1) * (1 - .72 * np.clip((i / FPS - t0 - .22) / .5, 0, 1))
                if v > 0: r_ = im[Y:Y + h_, X:X + w_].astype("f4"); im[Y:Y + h_, X:X + w_] = (r_ * (1 - v) + r_ * col / 235 * v).clip(0, 255).astype("u1")
        if L:
            sb, sf_ = k["layers"]; at_ = lambda src, sh, zz: cv2.remap(src, ((xx - W / 2) / zz + W / 2 + ox + sh * cx).astype("f4"), ((yy - H / 2) / zz + H / 2 + oy + sh * cy).astype("f4"), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
            zf = z0 + (z - z0) * 1.5; mk = np.clip(at_(L[1], sf_, zf), 0, 1)[..., None]; a = (at_(L[0], sb, z).astype("f4") * (1 - mk) + at_(L[2], sf_, zf).astype("f4") * mk) * vig[..., None]
        else: a = cv2.remap(im, mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT).astype("f4") * vig[..., None]
        g = np.random.default_rng(i // (2 if k.get("step") else 1)).normal(0, k.get("grain", 2.6), (H // 2, W // 2)).astype("f4").repeat(2, 0).repeat(2, 1)[..., None]; b = np.clip(a * k.get("gain", 1.06) + g, 0, 255).astype("u1")
        if at is not None: cv2.imwrite(out, b, [1, 91])
        else: enc.stdin.write(b.tobytes())
    if enc: enc.stdin.close(); enc.wait()
if __name__ == "__main__": main(*sys.argv[1:4], float(sys.argv[4]), json.loads(sys.argv[5]), float(sys.argv[7]) if len(sys.argv) > 7 else None)
