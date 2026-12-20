"""A quick punch-in: the picture jumps closer with one soft white flash, then holds."""
DESCRIBE = "a quick punch-in zoom with one soft flash at the start of the line: a shock, a reveal, a punchline"
EFFECT = "punch_in"
SFX = "impact"


def draw(ctx, t, u, fw, fh):
    from engine.extras import kit as K
    k = K.seg(u, 0.0, 0.07)
    snap = K.snapshot(ctx)
    K.repaint(ctx, snap, fw, fh, zoom=1 + 0.14 * k)
    a = 0.35 * (1 - K.lin(u, 0.0, 0.08))
    if a > 0:
        ctx.set_source_rgba(1, 1, 1, a)
        ctx.paint()
