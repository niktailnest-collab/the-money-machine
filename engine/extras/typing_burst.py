"""A quick burst of keyboard clicks."""
DESCRIBE = "a quick burst of keyboard typing (about 1.2 s): typing a message, coding, writing fast"
SOUND = "typing_burst"


def make(sr, rng):
    import numpy as np
    from engine.extras import kit as K
    n = int(sr * 1.2)
    out = np.zeros(n, np.float32)
    pos = int(sr * 0.02)
    while pos < n - int(sr * 0.06):
        ln = int(sr * 0.025)
        click = K.noise(rng, ln, 2) * np.exp(-np.arange(ln) / (sr * 0.004))
        click += 0.4 * np.sin(2 * np.pi * rng.uniform(1800, 2600) * np.arange(ln) / sr) * np.exp(-np.arange(ln) / (sr * 0.003))
        out[pos:pos + ln] += click * rng.uniform(0.5, 1.0)
        pos += int(sr * rng.uniform(0.06, 0.13))
    return K.fade(K.norm(out, 0.45), sr, 0.003, 0.04)
