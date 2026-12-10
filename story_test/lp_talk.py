"""Animate a painted face with LivePortrait (MIT code + weights), driven by numbers
instead of a driving video: mouth openness from the lip-sync track, blinks,
eyebrows, smile and small natural head movements.

Licence note: LivePortrait's original pipeline uses InsightFace detection models,
which are non-commercial. They are NOT used here: the face is found with MediaPipe
(Apache-2.0) and LivePortrait's own landmark model, then cropped with its crop code.
"""
import math
import os
import sys

import cv2
import numpy as np
import torch

LP_DIR = os.environ.get("LP_DIR", "LivePortrait")
sys.path.insert(0, LP_DIR)

from src.config.crop_config import CropConfig  # noqa: E402
from src.config.inference_config import InferenceConfig  # noqa: E402
from src.live_portrait_wrapper import LivePortraitWrapper  # noqa: E402
from src.utils.camera import get_rotation_matrix  # noqa: E402
from src.utils.crop import crop_image, paste_back, prepare_paste_back  # noqa: E402
from src.utils.human_landmark_runner import LandmarkRunner  # noqa: E402
from src.utils.retargeting_utils import calc_eye_close_ratio, calc_lip_close_ratio  # noqa: E402


def mediapipe_pt5(img_rgb, model_path):
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision
    fl = vision.FaceLandmarker.create_from_options(
        vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path=model_path), num_faces=1))
    r = fl.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(img_rgb)))
    if not r.face_landmarks:
        return None
    h, w = img_rgb.shape[:2]
    p = np.array([[q.x * w, q.y * h] for q in r.face_landmarks[0]], np.float32)
    # image-left eye, image-right eye, nose tip, image-left mouth corner, image-right mouth corner
    return np.stack([(p[33] + p[133]) / 2, (p[362] + p[263]) / 2, p[1], p[61], p[291]]).astype(np.float32)


class Talker:
    def __init__(self, face_model):
        cpu = not torch.cuda.is_available()
        self.cfg = InferenceConfig(flag_force_cpu=cpu, flag_use_half_precision=not cpu)
        self.w = LivePortraitWrapper(self.cfg)
        self.crop_cfg = CropConfig()
        self.lmk = LandmarkRunner(ckpt_path=self.crop_cfg.landmark_ckpt_path,
                                  onnx_provider="cpu" if cpu else "cuda", device_id=0)
        self.face_model = face_model
        self.dev = self.w.device

    @torch.no_grad()
    def prepare(self, img_rgb, box=None):
        """box = (x, y, w, h) of the face, for stylised faces (e.g. anime) that MediaPipe can't find."""
        pt5 = mediapipe_pt5(img_rgb, self.face_model)
        if pt5 is None and box is not None:
            x, y, w, h = box
            pt5 = np.array([[x + 0.32 * w, y + 0.45 * h], [x + 0.68 * w, y + 0.45 * h], [x + 0.5 * w, y + 0.62 * h],
                            [x + 0.38 * w, y + 0.78 * h], [x + 0.62 * w, y + 0.78 * h]], np.float32)
        if pt5 is None:
            return False
        c = self.crop_cfg
        crop = crop_image(img_rgb, pt5, dsize=c.dsize, scale=c.scale, vx_ratio=c.vx_ratio, vy_ratio=c.vy_ratio,
                          flag_do_rot=True)
        lmk = self.lmk.run(img_rgb, pt5)
        I_s = self.w.prepare_source(cv2.resize(crop["img_crop"], (256, 256), interpolation=cv2.INTER_AREA))
        self.info = self.w.get_kp_info(I_s)
        self.f_s = self.w.extract_feature_3d(I_s)
        self.x_s = self.w.transform_keypoint(self.info)
        self.R_s = get_rotation_matrix(self.info["pitch"], self.info["yaw"], self.info["roll"])
        self.src_eye = calc_eye_close_ratio(lmk[None])          # 1x2
        self.src_lip = calc_lip_close_ratio(lmk[None])          # 1x1
        self.M = crop["M_c2o"]
        self.img = img_rgb
        self.mask = prepare_paste_back(self.cfg.mask_crop, self.M, dsize=(img_rgb.shape[1], img_rgb.shape[0]))
        return True

    @torch.no_grad()
    def frame(self, mouth=0.0, blink=0.0, brow=0.0, smile=0.0, yaw=0.0, pitch=0.0, roll=0.0, jaw=0.0):
        i = self.info
        R_d = get_rotation_matrix(i["pitch"] + pitch, i["yaw"] + yaw, i["roll"] + roll)
        delta = i["exp"].clone()
        if smile:
            delta[0, 20, 1] += smile * -0.01
            delta[0, 14, 1] += smile * -0.02
            delta[0, 17, 1] += smile * 0.0065
            delta[0, 17, 2] += smile * 0.003
            delta[0, 13, 1] += smile * -0.00275
            delta[0, 16, 1] += smile * -0.00275
            delta[0, 3, 1] += smile * -0.0035
            delta[0, 7, 1] += smile * -0.0035
        if jaw:  # direct mouth-open expression ("aaa"), strong enough for anime faces
            delta[0, 19, 1] += jaw * 0.001
            delta[0, 19, 2] += jaw * 0.0001
            delta[0, 17, 1] += jaw * -0.0001
        if brow:
            delta[0, 1, 1] += brow * 0.001
            delta[0, 2, 1] += brow * -0.001
        t = i["t"].clone()
        t[..., 2] = 0  # no z shift, as in LivePortrait
        x_d = i["scale"][..., None] * (i["kp"] @ R_d + delta) + t[:, None, :]
        if blink > 0.02:
            tgt = float(self.src_eye.mean()) * (1 - blink)
            ratio = torch.tensor(np.concatenate([self.src_eye, [[tgt]]], 1), dtype=torch.float32, device=self.dev)
            x_d = x_d + self.w.retarget_eye(self.x_s, ratio)
        if mouth > 0.02:
            tgt = max(float(self.src_lip[0, 0]), 0.08 + 0.5 * mouth)
            ratio = torch.tensor([[float(self.src_lip[0, 0]), tgt]], dtype=torch.float32, device=self.dev)
            x_d = x_d + self.w.retarget_lip(self.x_s, ratio)
        x_d = self.w.stitching(self.x_s, x_d)
        out = self.w.warp_decode(self.f_s, self.x_s, x_d)
        crop = self.w.parse_output(out["out"])[0]
        return paste_back(crop, self.M, self.img, self.mask)


def controls(t, line_start, line_end, cues, mode, extras, seed=0):
    """Per-frame face controls. mode: 'speak' or 'listen'."""
    OPEN = {"X": 0.0, "A": 0.05, "B": 0.3, "C": 0.6, "D": 0.95, "E": 0.55, "F": 0.35, "G": 0.25, "H": 0.55}
    mouth = 0.0
    speaking = mode == "speak" and line_start <= t < line_end
    if speaking:
        for dt in (0.0, -1 / 24, 1 / 24):  # light smoothing around the frame
            for c in cues:
                if c["start"] <= t - line_start + dt < c["end"]:
                    mouth += OPEN.get(c["value"], 0.0) / 3
    ph = seed * 1.7
    blink = 0.0
    for bt in np.arange(0.9 + (seed % 3) * 0.4, 30, 2.9 + (seed % 2) * 0.7):
        if 0 <= t - bt < 0.18:
            blink = 1 - abs(1 - 2 * (t - bt) / 0.18)
    k = 1.6 if speaking else 0.8
    yaw = k * 2.2 * math.sin(t * 0.9 + ph) + (1.2 * math.sin(t * 2.3 + ph) if speaking else 0)
    pitch = k * 1.4 * math.sin(t * 1.3 + ph * 2) + (2.0 * mouth if speaking else 0)
    roll = 1.2 * math.sin(t * 0.7 + ph)
    brow = extras.get("brow", 0.0) * (0.6 + 0.4 * math.sin(t * 1.1)) + (0.4 * mouth if speaking else 0)
    smile = extras.get("smile", 0.0)
    return dict(mouth=min(mouth, 1.0), blink=blink, brow=brow, smile=smile, yaw=yaw, pitch=pitch, roll=roll)
