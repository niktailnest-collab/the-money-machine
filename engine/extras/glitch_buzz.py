"""A short digital glitch buzz with stutters."""
DESCRIBE = "a short digital glitch buzz with stutters: a bug, an error, AI going weird, a crash"
SOUND = "glitch_buzz"


def make(sr, rng):
    import numpy as np
    from engine.extras import kit as K
    n = int(sr * 0.7)
    t = np.arange(n) / sr
    sq = np.sign(np.sin(2 * np.pi * 140 * t)) * 0.5 + np.sign(np.sin(2 * np.pi * 233 * t)) * 0.3
    gate = np.repeat(rng.random(n // int(sr * 0.035) + 1) > 0.35, int(sr * 0.035))[:n]
    crush = np.round(K.noise(rng, n, 1) * 3) / 3 * 0.3
    return K.fade(K.norm((sq + crush) * gate * np.exp(-t * 1.5), 0.35), sr, 0.004, 0.05)
