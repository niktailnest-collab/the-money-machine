"""Two slow, low heartbeats."""
DESCRIBE = "two slow low heartbeats (lub-dub, lub-dub): nerves, waiting for a result, tension"
SOUND = "heartbeat"


def make(sr, rng):
    import numpy as np
    from engine.extras import kit as K
    n = int(sr * 1.8)
    t = np.arange(n) / sr
    out = np.zeros(n, np.float32)
    for start in (0.05, 0.95):
        for off, amp in ((0.0, 1.0), (0.22, 0.7)):
            tt = t - start - off
            m = tt >= 0
            out[m] += (amp * np.sin(2 * np.pi * 52 * tt[m]) * np.exp(-tt[m] * 22)).astype(np.float32)
    return K.fade(K.norm(out, 0.55), sr, 0.002, 0.08)
