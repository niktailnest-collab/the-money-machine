"""A deep cinematic hit."""
DESCRIBE = "a deep cinematic hit (a boom with a thud): a shock reveal, a big number landing, a hard cut"
SOUND = "impact"


def make(sr, rng):
    import numpy as np
    from engine.extras import kit as K
    n = int(sr * 1.4)
    t = np.arange(n) / sr
    body = K.tone(sr, 1.4, 55 + 60 * np.exp(-t * 10)) * np.exp(-t * 3.2)
    thud = K.noise(rng, n, 24) * np.exp(-t * 18) * 2.5
    return K.fade(K.norm(body + thud, 0.55), sr, 0.002, 0.1)
