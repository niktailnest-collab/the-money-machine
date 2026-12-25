"""Photo -> paper cut-out: background removed, white scissor edge, print dots. python3 lab/cutout.py IN OUT.png [--height 900] [--dots 1]"""
import argparse, os, cv2, numpy as np, onnxruntime as ort
P = argparse.ArgumentParser(); P.add_argument("src"); P.add_argument("out"); P.add_argument("--height", type=int, default=900); P.add_argument("--dots", type=int, default=1); P.add_argument("--edge", type=int, default=9); A = P.parse_args()
im = cv2.imread(A.src); s = ort.InferenceSession(os.environ.get("MATTE", "/tmp/w/mod/isnet-general-use.onnx")); x = cv2.resize(im[:, :, ::-1], (1024, 1024), interpolation=cv2.INTER_AREA).astype("f4") / 255 - .5
m = cv2.resize(np.clip(s.run(None, {s.get_inputs()[0].name: x.transpose(2, 0, 1)[None]})[0][0, 0], 0, 1), (im.shape[1], im.shape[0])); n, lab, st, _ = cv2.connectedComponentsWithStats((m > .5).astype("u1")); keep = 1 + int(np.argmax(st[1:, 4])); m = m * (cv2.dilate((lab == keep).astype("u1"), np.ones((9, 9))) > 0)
X, Y, W, H = cv2.boundingRect((m > .4).astype("u1")); p = 6; cut = lambda a: a[max(0, Y - p):Y + H + p, max(0, X - p):X + W + p]; im, m = cut(im), cut(m); k = A.height / im.shape[0]; im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_LANCZOS4); m = cv2.resize(m, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_CUBIC)
e = A.edge; b = 3 * e; touch = [m[-1].max() > .5, m[:, 0].max() > .5, m[:, -1].max() > .5]; im = cv2.copyMakeBorder(im, b, b, b, b, cv2.BORDER_REPLICATE).astype("f4"); m = cv2.copyMakeBorder(m, b, b, b, b, cv2.BORDER_CONSTANT, value=0)
im = np.clip((im - 128) * 1.12 + 134, 0, 255)
if A.dots:
    g = cv2.GaussianBlur(cv2.cvtColor(im.astype("u1"), cv2.COLOR_BGR2GRAY).astype("f4") / 255, (0, 0), 1.5); yy, xx = np.mgrid[0:im.shape[0], 0:im.shape[1]].astype("f4"); c = 7.0; u, v = (xx + yy) * .7071 / c, (xx - yy) * .7071 / c; d = (np.cos(2 * np.pi * u) + np.cos(2 * np.pi * v)) / 4 + .5
    ink = np.clip((d - (g * 1.25 - .02)) * 6, 0, 1) * np.clip((.72 - g) * 3, 0, 1); im = im * (1 - .55 * ink[..., None])
q = np.random.default_rng(4); big = cv2.dilate((m > .5).astype("u1") * 255, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * e + 1, 2 * e + 1)))
C, _ = cv2.findContours(big, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE); edge = np.zeros_like(big); C = [cv2.approxPolyDP(c, 2.6, True) for c in C if cv2.contourArea(c) > 400]; cv2.fillPoly(edge, C, 255, cv2.LINE_AA)  # straight little scissor strokes
a = edge.astype("f4") / 255; f = m[..., None]; rgb = im * f + 250 * (1 - f); o = np.dstack([rgb, a * 255]); cv2.imwrite(A.out, np.clip(o, 0, 255).astype("u1")); print(A.out, o.shape)
