"""Rain streaks over a darker, bluer picture: a gloomy mood."""
DESCRIBE = "rain falls over a darker, bluer picture: a gloomy time, sadness, a setback, a long lonely night"
EFFECT = "rain_mood"
SFX = "rain"


def draw(ctx, t, u, fw, fh):
    import random
    from engine.extras import kit as K
    k = K.seg(u, 0.0, 0.15)
    ctx.set_source_rgba(0.05, 0.10, 0.25, 0.28 * k)
    ctx.paint()
    s = min(fw, fh) / 1080
    rnd = random.Random(11)
    ctx.set_line_cap(1)
    for i in range(110):
        x0, sp, ln = rnd.uniform(-0.1, 1.1), rnd.uniform(0.9, 1.5), rnd.uniform(40, 80) * s
        y = ((rnd.random() + t * sp * 1.4) % 1.2 - 0.1) * fh
        x = x0 * fw - (y / fh) * 0.08 * fw
        ctx.move_to(x, y)
        ctx.line_to(x - ln * 0.18, y + ln)
        ctx.set_source_rgba(0.75, 0.85, 1.0, 0.45 * k)
        ctx.set_line_width(2.6 * s)
        ctx.stroke()
