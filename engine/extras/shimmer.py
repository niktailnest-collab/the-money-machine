"""A magical sparkling shimmer: quick high bell notes going up."""
DESCRIBE = "a sparkling shimmer (quick high bell notes going up): magic, a win, something appearing, sparkles"
SOUND = "shimmer"


def make(sr, rng):
    import numpy as np
    from engine.extras import kit as K
    n = int(sr * 1.4)
    t = np.arange(n) / sr
    out = np.zeros(n, np.float32)
    notes = (1568, 1760, 2093, 2349, 2637, 3136, 3520)
    for i, f in enumerate(notes):
        st = i * 0.07
        tt = np.clip(t - st, 0, None)
        out += (np.sin(2 * np.pi * f * tt) * np.exp(-tt * 6) * (t >= st)).astype(np.float32)
    return K.fade(K.norm(out, 0.4), sr, 0.003, 0.1)
