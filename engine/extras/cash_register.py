"""A cash register: a drawer clunk and a bright bell."""
DESCRIBE = "a cash register 'ka-ching' (drawer clunk + bell): a sale, money made, a price"
SOUND = "cash_register"


def make(sr, rng):
    import numpy as np
    from engine.extras import kit as K
    n = int(sr * 1.1)
    t = np.arange(n) / sr
    clunk = K.noise(rng, n, 10) * np.exp(-t * 40) * 1.2
    bt = np.clip(t - 0.09, 0, None)
    bell = sum(np.sin(2 * np.pi * f * bt) * w for f, w in ((2093, 1.0), (2637, 0.6), (4186, 0.3))) * \
        np.exp(-bt * 5) * (t > 0.09)
    return K.fade(K.norm(clunk + bell * 0.8, 0.5), sr, 0.002, 0.05)
