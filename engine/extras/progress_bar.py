"""A big progress bar filling up to a percentage."""
DESCRIBE = ("a big progress bar fills to the value ('73%'; a non-percent value fills it all), label = what is "
            "progressing: a goal getting closer, a launch loading, how far along")
KIND = "progress_bar"
SFX = "riser"
DEMO = {"value": "73%", "label": "of the way to $10k a month"}


def draw(ctx, show, u):
    from engine.extras import kit as K
    val = K.value(show, 14)
    n = K.number(val)
    frac = min(1.0, max(0.0, n / 100.0)) if n is not None and "%" in val else 1.0
    g = K.seg(u, 0.05, 0.8)
    cur = frac * g
    x0, y0, w, h = 160, 380, 1280, 150
    lab = K.label(show)
    if lab:
        K.text(ctx, lab, 800, 260, K.fit(ctx, lab, 70, 1400), K.WHITE, stroke=9)
    K.shadow(ctx, x0, y0, w, h, h / 2)
    K.rrect(ctx, x0, y0, w, h, h / 2)
    K.fill_stroke(ctx, (0.88, 0.90, 0.94), 8)
    if cur > 0.005:
        fw = max(h, w * cur)
        ctx.save()
        K.rrect(ctx, x0 + 12, y0 + 12, w - 24, h - 24, (h - 24) / 2)
        ctx.clip()
        K.rrect(ctx, x0 + 12, y0 + 12, fw - 24, h - 24, (h - 24) / 2)
        col = K.GREEN if frac >= 0.999 and g >= 1 else K.TEAL
        ctx.set_source_rgb(*col)
        ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 0.22)  # moving stripes on the fill
        off = (u * 240) % 80
        for i in range(-2, int(fw / 80) + 2):
            x = x0 + i * 80 + off
            ctx.move_to(x, y0 + h)
            ctx.line_to(x + 40, y0 + h)
            ctx.line_to(x + 90, y0)
            ctx.line_to(x + 50, y0)
            ctx.close_path()
        ctx.clip()
        K.rrect(ctx, x0 + 12, y0 + 12, fw - 24, h - 24, (h - 24) / 2)
        ctx.fill()
        ctx.restore()
    if val:
        s = f"{round(cur * 100)}%" if "%" in val and n is not None else val if g > 0.6 else ""
        if s:
            K.text(ctx, s, 800, 690, K.fit(ctx, s, 140, 1200), K.GOLD, stroke=12)
    for i in range(1, 4):  # quarter ticks
        x = x0 + w * i / 4
        ctx.move_to(x, y0 + h + 14)
        ctx.line_to(x, y0 + h + 36)
        ctx.set_source_rgba(1, 1, 1, 0.6)
        ctx.set_line_width(6)
        ctx.stroke()
