"""A before/after card: a slider wipes from the grey 'before' to the bright 'after'."""
DESCRIBE = ("before/after card: a slider wipes from a grey BEFORE side to a bright AFTER side (items = [before, "
            "after], e.g. ['10 hours a week', '20 minutes']): a transformation, what changed")
KIND = "before_after"
SFX = "swoosh_up"
DEMO = {"label": "Writing one report", "items": ["6 hours", "15 minutes"]}


def draw(ctx, show, u):
    from engine.extras import kit as K
    it = K.items(show, 2, 30)
    before, after = (it + ["", ""])[:2] if len(it) >= 2 else ("Before", K.value(show) or "After")
    x0, y0, w, h = 140, 190, 1320, 560
    lab = K.label(show)
    if lab:
        K.text(ctx, lab, 800, 130, K.fit(ctx, lab, 64, 1400), K.WHITE, stroke=9)
    K.shadow(ctx, x0, y0, w, h, 34)
    split = x0 + w * (1 - 0.5 * K.seg(u, 0.15, 0.75))  # the slider moves from the right edge to the middle

    def side(col, title, words, tcol, cx):
        K.rrect(ctx, x0, y0, w, h, 34)
        ctx.set_source_rgb(*col)
        ctx.fill()
        K.rrect(ctx, cx - 150, y0 + 50, 300, 70, 35)
        ctx.set_source_rgb(*tcol)
        ctx.fill()
        K.text(ctx, title, cx, y0 + 103, 42, K.WHITE)
        lines = K.wrap(ctx, words, 84, w / 2 - 120)[:3]
        size = 84 if len(lines) <= 2 else 64
        for i, ln in enumerate(lines):
            K.text(ctx, ln, cx, y0 + 330 + (i - (len(lines) - 1) / 2) * size * 1.15, K.fit(ctx, ln, size, w / 2 - 80),
                   K.INK)
    side((0.80, 0.81, 0.85), "BEFORE", before, (0.45, 0.47, 0.55), x0 + w / 4)
    ctx.save()
    ctx.rectangle(split, 0, 1600, 900)
    ctx.clip()
    side((0.99, 0.90, 0.60), "AFTER", after, K.GREEN, x0 + 3 * w / 4)
    ctx.restore()
    K.rrect(ctx, x0, y0, w, h, 34)
    ctx.set_source_rgb(*K.INK)
    ctx.set_line_width(7)
    ctx.stroke()
    if split < x0 + w - 2:  # the slider handle
        ctx.rectangle(split - 5, y0, 10, h)
        ctx.set_source_rgb(*K.WHITE)
        ctx.fill_preserve()
        ctx.set_source_rgb(*K.INK)
        ctx.set_line_width(3)
        ctx.stroke()
        K.ellipse(ctx, split, y0 + h / 2, 44, 44)
        K.fill_stroke(ctx, K.WHITE, 6)
        for s in (-1, 1):
            ctx.move_to(split + s * 10, y0 + h / 2 - 14)
            ctx.line_to(split + s * 26, y0 + h / 2)
            ctx.line_to(split + s * 10, y0 + h / 2 + 14)
            ctx.close_path()
            ctx.set_source_rgb(*K.INK)
            ctx.fill()
