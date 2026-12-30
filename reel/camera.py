"""A painted still becomes a shot: the camera moves through it. Near things move more than far ones (each picture comes with its depth, kaggle/doc/run.py), so it looks
filmed and not like a slide that is zoomed. No graphics card needed: about a second of picture in two seconds.

shot(src, depth, out, seconds, kind, tall) -> [frame files] at 30 pictures a second, or None when something is missing (then the still is simply zoomed, as before).
"""
import os

FPS = 30
#        sideways, up/down, push at the end (near things), start
MOVES = [(-1.0, 0.1, .11, 0.0), (0.9, -0.2, .03, .07), (0.1, 0.8, .12, 0.0), (1.0, 0.2, .09, 0.0), (-0.9, -0.3, .02, .08), (0.2, -0.9, .10, 0.0)]
HIT = (0.0, 0.0, .24, 0.0)  # the turn of the story: a hard push


def shot(src, depth, out, seconds, kind=0, tall=False, crop=None, hit=False, side=.017):
    N = max(2, int(round(seconds * FPS)) + 2)
    had = [os.path.join(out, f"{i:04d}.jpg") for i in range(N)]
    if os.path.exists(os.path.join(out, f"done_{N}")):  # (the film is laid out up to three times: once is enough)
        return had
    try:
        import cv2
        import numpy as np
    except ImportError:
        return None
    im, dp = cv2.imread(src), cv2.imread(depth, 0) if os.path.exists(depth) else None
    if im is None or dp is None or dp.shape[:2] != im.shape[:2]:
        return None
    if crop:
        w, h, x, y = crop
        im, dp = im[y:y + h, x:x + w], dp[y:y + h, x:x + w]
    W, H = (1144, 2036) if tall else (2036, 1144)
    k = max(W / im.shape[1], H / im.shape[0])
    big = lambda a, how: cv2.resize(a, (round(a.shape[1] * k), round(a.shape[0] * k)), interpolation=how)  # noqa: E731
    im, dp = big(im, cv2.INTER_LANCZOS4), big(dp, cv2.INTER_CUBIC)
    y, x = (im.shape[0] - H) // 2, (im.shape[1] - W) // 2
    im, dp = im[y:y + H, x:x + W], dp[y:y + H, x:x + W].astype("f4") / 255
    im = np.clip(im.astype("f4") * 1.55 - cv2.GaussianBlur(im, (0, 0), 1.6).astype("f4") * .55, 0, 255).astype("u1")
    lo, hi = np.percentile(dp, 3), np.percentile(dp, 97)
    if hi - lo < .04:
        dp[:] = .5
    else:
        dp = np.clip((dp - lo) / (hi - lo), 0, 1)
    n = max(3, W // 130) | 1  # (edges of near things reach a little outwards and are soft: no torn outlines)
    dp = cv2.GaussianBlur(cv2.dilate(dp, np.ones((n, n), "u1")), (0, 0), W / 150)
    sx, sy, z1, z0 = HIT if hit else MOVES[kind % len(MOVES)]
    gy, gx = np.mgrid[0:H, 0:W].astype("f4")
    cx, cy = W * (.5 + .1 * sx), H * (.46 if tall else .48)
    os.makedirs(out, exist_ok=True)
    files, move = [], side * (1 if seconds > 1.2 else .7)
    for i in range(N):
        u = i / (N - 1)
        u = 1 - (1 - u) ** 2.6 if hit else u + .35 * u * (1 - u)  # (starts quickly, never stands still)
        z = 1.035 + (z0 + (z1 - z0) * u) * (.45 + .85 * dp)
        s = (2 * u - 1) * move * W
        mx = cx + (gx - cx) / z + s * sx * (dp - .45)
        my = cy + (gy - cy) / z + s * sy * (dp - .45)
        f = os.path.join(out, f"{i:04d}.jpg")
        cv2.imwrite(f, cv2.remap(im, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT), [cv2.IMWRITE_JPEG_QUALITY, 90])
        files.append(f)
    open(os.path.join(out, f"done_{N}"), "w").close()
    return files
