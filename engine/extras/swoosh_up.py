"""An upward airy swoosh."""
DESCRIBE = "a short upward airy swoosh: something rising, sliding in, a graphic appearing"
SOUND = "swoosh_up"


def make(sr, rng):
    import numpy as np
    from engine.extras import kit as K
    n = int(sr * 0.6)
    t = np.arange(n) / sr
    env = np.sin(np.pi * t / 0.6) ** 2
    lo = K.noise(rng, n, 14)
    hi = K.noise(rng, n, 3)
    mix = (1 - t / 0.6) * lo + (t / 0.6) * hi * 0.6
    return K.fade(K.norm(mix * env + 0.15 * K.tone(sr, 0.6, 300 + 900 * t / 0.6) * env, 0.45), sr, 0.005, 0.03)
