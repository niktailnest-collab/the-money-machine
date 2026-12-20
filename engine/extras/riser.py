"""A rising whoosh that builds tension and lifts into the next moment."""
DESCRIBE = "a rising synth whoosh (about 2 s) that builds up: before a reveal, a number climbing, anticipation"
SOUND = "riser"


def make(sr, rng):
    import numpy as np
    from engine.extras import kit as K
    n = int(sr * 2.0)
    t = np.arange(n) / sr
    env = (t / 2.0) ** 2
    hz = 180 + 900 * (t / 2.0) ** 2
    a = 0.5 * K.tone(sr, 2.0, hz) + 0.3 * K.tone(sr, 2.0, hz * 1.5) + 0.6 * K.noise(rng, n, 6) * env
    return K.fade(K.norm(a * env, 0.5), sr, 0.01, 0.06)
