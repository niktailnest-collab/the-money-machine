"""A snare drum roll ending on a hit."""
DESCRIBE = "a snare drum roll ending on a cymbal-like hit (about 2 s): the big reveal, 'and the result was...'"
SOUND = "drumroll"


def make(sr, rng):
    import numpy as np
    from engine.extras import kit as K
    n = int(sr * 2.2)
    out = np.zeros(n, np.float32)
    t = 0.02
    while t < 1.6:
        p = int(t * sr)
        ln = int(sr * 0.05)
        tt = np.arange(ln) / sr
        out[p:p + ln] += (K.noise(rng, ln, 2) * 0.8 + np.sin(2 * np.pi * 190 * tt) * 0.4) * np.exp(-tt * 60) * \
            (0.35 + 0.5 * t / 1.6)
        t += 0.045
    p = int(1.62 * sr)
    tt = np.arange(n - p) / sr
    out[p:] += (K.noise(rng, n - p, 1) * 0.9 + np.sin(2 * np.pi * 120 * tt)) * np.exp(-tt * 4.5)
    return K.fade(K.norm(out, 0.5), sr, 0.003, 0.08)
