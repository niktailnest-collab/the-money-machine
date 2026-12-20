"""A small crowd cheering and clapping (synthesized)."""
DESCRIBE = "a small crowd cheering and clapping (about 2.5 s): a celebration, a launch that worked, applause"
SOUND = "cheer_crowd"


def make(sr, rng):
    import numpy as np
    from engine.extras import kit as K
    n = int(sr * 2.5)
    t = np.arange(n) / sr
    env = np.minimum(1, t / 0.25) * np.minimum(1, (2.5 - t) / 1.0)
    voices = np.zeros(n, np.float32)
    for _ in range(9):  # voices: noisy vowels gliding up ('wooo')
        f0 = rng.uniform(180, 420)
        vib = 1 + 0.03 * np.sin(2 * np.pi * rng.uniform(4, 7) * t)
        hz = f0 * (1 + 0.25 * np.minimum(1, t / 0.6)) * vib
        voices += K.tone(sr, 2.5, hz) * 0.25 + K.tone(sr, 2.5, hz * 2) * 0.12
    voices *= (0.6 + 0.4 * K.noise(rng, n, 400))
    claps = np.zeros(n, np.float32)
    for _ in range(70):
        p = int(rng.uniform(0.05, 2.3) * sr)
        ln = int(sr * 0.02)
        claps[p:p + ln] += K.noise(rng, ln, 1) * np.exp(-np.arange(ln) / (sr * 0.004)) * rng.uniform(0.3, 1)
    return K.fade(K.norm((voices * 0.6 + claps + K.noise(rng, n, 30) * 0.3) * env, 0.45), sr, 0.01, 0.1)
