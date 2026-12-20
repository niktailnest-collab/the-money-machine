"""A camera shutter click."""
DESCRIBE = "a camera shutter click: a photo, a snapshot moment, a screenshot, a freeze"
SOUND = "camera_shutter"


def make(sr, rng):
    import numpy as np
    from engine.extras import kit as K
    n = int(sr * 0.35)
    t = np.arange(n) / sr
    out = K.noise(rng, n, 3) * np.exp(-t * 90)
    t2 = np.clip(t - 0.09, 0, None)
    out += K.noise(rng, n, 2) * np.exp(-t2 * 120) * (t > 0.09) * 0.8
    return K.fade(K.norm(out, 0.45), sr, 0.002, 0.04)
