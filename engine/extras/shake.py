"""The picture shakes hard for a moment, then settles."""
DESCRIBE = "the screen shakes at the start of the line and settles: a crash, bad news hitting, an explosion of success"
EFFECT = "shake"
SFX = "impact"


def draw(ctx, t, u, fw, fh):
    import math
    from engine.extras import kit as K
    decay = (1 - K.lin(u, 0.0, 0.35)) ** 2
    if decay <= 0.001:
        return
    s = min(fw, fh) * 0.018 * decay
    dx = s * (math.sin(t * 41.0) + 0.5 * math.sin(t * 73.0))
    dy = s * (math.cos(t * 37.0) + 0.5 * math.sin(t * 59.0))
    snap = K.snapshot(ctx)
    K.repaint(ctx, snap, fw, fh, zoom=1.05, dx=dx, dy=dy, rot=0.006 * decay * math.sin(t * 29.0))
