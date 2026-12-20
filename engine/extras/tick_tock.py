"""A clock ticking: four ticks and tocks."""
DESCRIBE = "a clock ticking (tick, tock, tick, tock): a countdown, a deadline, time running out"
SOUND = "tick_tock"


def make(sr, rng):
    import numpy as np
    from engine.extras import kit as K
    n = int(sr * 2.0)
    out = np.zeros(n, np.float32)
    for i in range(4):
        p = int((0.02 + i * 0.5) * sr)
        ln = int(sr * 0.05)
        tt = np.arange(ln) / sr
        hz = 2400 if i % 2 == 0 else 1700
        out[p:p + ln] += (np.sin(2 * np.pi * hz * tt) * 0.6 + K.noise(rng, ln, 2) * 0.4) * np.exp(-tt * 120)
    return K.fade(K.norm(out, 0.45), sr, 0.002, 0.05)
