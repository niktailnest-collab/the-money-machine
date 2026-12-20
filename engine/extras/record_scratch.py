"""A record-scratch: a quick back-and-forth zip."""
DESCRIBE = "a record scratch: a sudden stop, 'wait, rewind', a freeze-frame, a plot twist"
SOUND = "record_scratch"


def make(sr, rng):
    import numpy as np
    from engine.extras import kit as K
    n = int(sr * 0.55)
    t = np.arange(n) / sr
    speed = np.where(t < 0.22, 1 + 3 * t / 0.22, 4 - 3.6 * (t - 0.22) / 0.33)
    hz = 220 * speed
    grit = K.noise(rng, n, 2) * 0.5
    a = (K.tone(sr, 0.55, hz) * 0.6 + K.tone(sr, 0.55, hz * 2.3) * 0.3 + grit) * np.exp(-((t - 0.2) ** 2) / 0.03)
    return K.fade(K.norm(a, 0.5), sr, 0.005, 0.05)
