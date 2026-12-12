"""Make a painted face talk and blink, on the CPU, with no AI model licences to worry about.

MediaPipe (Apache-2.0) finds the face landmarks once per painting. Then per frame:
- mouth: the lower lip and jaw are pushed down with a smooth warp and the gap is painted
  as a mouth interior (dark, with a hint of teeth), so the lips really part
- blink: the eye is covered with eyelid skin sampled from just above the eye, plus a lash line
- brows: lifted with a small warp (for surprise / emphasis)
"""
import cv2
import numpy as np

UPPER_IN = [78, 191, 80, 81, 82, 13, 312, 311, 310, 415, 308]
LOWER_IN = [308, 324, 318, 402, 317, 14, 87, 178, 88, 95, 78]
EYES = {
    "l": [33, 246, 161, 160, 159, 158, 157, 173, 133, 155, 154, 153, 145, 144, 163, 7],
    "r": [362, 398, 384, 385, 386, 387, 388, 466, 263, 249, 390, 373, 374, 380, 381, 382],
}
BROWS = [70, 63, 105, 66, 107, 336, 296, 334, 293, 300]
CHIN = 152


def find_landmarks(img_u8, model_path):
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision
    fl = vision.FaceLandmarker.create_from_options(
        vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path=model_path), num_faces=1))
    r = fl.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(img_u8)))
    if not r.face_landmarks:
        return None
    h, w = img_u8.shape[:2]
    return np.array([[p.x * w, p.y * h] for p in r.face_landmarks[0]], np.float32)


class FaceRig:
    def __init__(self, img, lm):
        """img: float32 HxWx3 in 0..1 (the painting at working size); lm: Nx2 landmarks in that size."""
        self.img, self.lm = img, lm
        up, lo = lm[UPPER_IN], lm[LOWER_IN]
        self.mouth_w = float(np.linalg.norm(lm[308] - lm[78]))
        self.mc = (lm[13] + lm[14]) / 2
        chin = lm[CHIN]
        x0 = int(min(lm[:, 0].min(), chin[0]) - 10)
        x1 = int(max(lm[:, 0].max(), chin[0]) + 10)
        y0 = int(lm[:, 1].min() - self.mouth_w)
        y1 = int(chin[1] + self.mouth_w * 1.2)
        H, W = img.shape[:2]
        self.box = (max(0, x0), max(0, y0), min(W, x1), min(H, y1))
        bx0, by0, bx1, by1 = self.box
        yy, xx = np.mgrid[by0:by1, bx0:bx1].astype(np.float32)
        self.xx, self.yy = xx, yy
        # jaw weight: 0 above the upper lip line, 1 at and below the lower lip,
        # with a soft ramp that widens away from the mouth (no visible tear), fading out past
        # the chin and towards the edges of the face box
        ux = up[:, 0]
        order = np.argsort(ux)
        upper_line = np.interp(xx, ux[order], up[order, 1])
        ramp = 2.5 + 0.55 * np.abs(xx - self.mc[0])
        below = np.clip((yy - upper_line) / ramp, 0, 1)
        sx = self.mouth_w * 0.95
        sy = max(chin[1] - self.mc[1], 10) * 0.9
        fall = np.exp(-(((xx - self.mc[0]) / sx) ** 2) - (np.clip(yy - chin[1], 0, None) / sy) ** 2)
        bw, bh = xx.shape[1], xx.shape[0]
        edge = (np.clip(np.minimum(xx - bx0, bx1 - 1 - xx) / 12, 0, 1) *
                np.clip(np.minimum(yy - by0, by1 - 1 - yy) / 12, 0, 1))
        self.jaw_w = (below * fall * edge).astype(np.float32)
        self.up, self.lo = up, lo
        # skin colour just above each eye, for eyelids
        self.lid = {}
        for k, idx in EYES.items():
            pts = lm[idx]
            top = pts[:, 1].min()
            cx = pts[:, 0].mean()
            hh = pts[:, 1].max() - top
            patch = img[int(top - hh * 1.6): int(top - hh * 0.6), int(cx - hh): int(cx + hh)]
            self.lid[k] = patch.reshape(-1, 3).mean(0) if patch.size else np.array([0.8, 0.6, 0.5])
        self.brow_w = None
        bp = lm[BROWS]
        bc = bp.mean(0)
        bw = bp[:, 0].max() - bp[:, 0].min()
        self.brow_w = np.exp(-(((xx - bc[0]) / (bw * 0.6)) ** 2) - (((yy - bc[1]) / (bw * 0.12)) ** 2))

    def render(self, base, mouth=0.0, blink=0.0, brow=0.0):
        """base: the (possibly already effect-free) painting; returns a copy with the face posed."""
        out = base.copy()
        bx0, by0, bx1, by1 = self.box
        d = mouth * self.mouth_w * 0.38
        mx = self.xx
        my = self.yy - d * self.jaw_w + brow * self.mouth_w * 0.12 * self.brow_w
        out[by0:by1, bx0:bx1] = cv2.remap(base, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        if mouth > 0.04:
            lo = self.lo.copy()
            # displaced lower inner lip
            ix = np.clip(np.round(lo[:, 0] - bx0).astype(int), 0, self.jaw_w.shape[1] - 1)
            iy = np.clip(np.round(lo[:, 1] - by0).astype(int), 0, self.jaw_w.shape[0] - 1)
            lo[:, 1] += d * self.jaw_w[iy, ix]
            poly = np.vstack([self.up, lo[::-1]]).astype(np.float32)
            mask = np.zeros(out.shape[:2], np.float32)
            cv2.fillPoly(mask, [np.round(poly * 4).astype(np.int32)], 1.0, cv2.LINE_AA, shift=2)
            mask = cv2.GaussianBlur(mask, (0, 0), 0.9)[..., None]
            interior = np.array([0.24, 0.07, 0.08], np.float32)
            teeth = np.zeros(out.shape[:2], np.float32)
            tpoly = np.vstack([self.up[2:-2], self.up[2:-2][::-1] + [0, max(1.5, d * 0.22)]]).astype(np.float32)
            cv2.fillPoly(teeth, [np.round(tpoly * 4).astype(np.int32)], 1.0, cv2.LINE_AA, shift=2)
            teeth = cv2.GaussianBlur(teeth, (0, 0), 1.0)[..., None] * mask * np.clip((mouth - 0.3) * 1.5, 0, 0.7)
            out = out * (1 - mask) + interior * mask
            out = out * (1 - teeth * 0.85) + np.array([0.86, 0.80, 0.74], np.float32) * teeth * 0.85
        if blink > 0.05:
            for k, idx in EYES.items():
                pts = self.lm[idx]
                upper = pts[:9]
                lower = np.vstack([pts[8:], pts[:1]])[::-1]  # same corner-to-corner direction
                lo_y = np.interp(upper[:, 0], lower[np.argsort(lower[:, 0]), 0], lower[np.argsort(lower[:, 0]), 1])
                closed = upper.copy()
                closed[:, 1] = upper[:, 1] + (lo_y - upper[:, 1]) * blink
                lid_top = upper.copy()
                lid_top[:, 1] -= 4
                poly = np.vstack([lid_top, closed[::-1]])
                mask = np.zeros(out.shape[:2], np.float32)
                cv2.fillPoly(mask, [np.round(poly * 4).astype(np.int32)], 1.0, cv2.LINE_AA, shift=2)
                ew = max(3, int((upper[:, 0].max() - upper[:, 0].min()) * 0.08))
                mask = cv2.dilate(mask, np.ones((ew, ew), np.uint8))
                mask = cv2.GaussianBlur(mask, (0, 0), ew * 0.5)[..., None]
                out = out * (1 - mask) + self.lid[k] * mask
                lash = np.round(closed * 4).astype(np.int32)
                cv2.polylines(out, [lash], False, (0.13, 0.08, 0.07), 3, cv2.LINE_AA, shift=2)
        return out
