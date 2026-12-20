"""A friendly two-note notification ding."""
DESCRIBE = "a friendly two-note notification ding: a message, a sale notification, a new follower"
SOUND = "ding"


def make(sr, rng):
    import numpy as np
    from engine.extras import kit as K
    n = int(sr * 0.9)
    t = np.arange(n) / sr
    a = np.sin(2 * np.pi * 1175 * t) * np.exp(-t * 8)
    t2 = np.clip(t - 0.11, 0, None)
    b = (np.sin(2 * np.pi * 1568 * t2) + 0.3 * np.sin(2 * np.pi * 3136 * t2)) * np.exp(-t2 * 6) * (t > 0.11)
    return K.fade(K.norm(a + b, 0.45), sr, 0.002, 0.05)
