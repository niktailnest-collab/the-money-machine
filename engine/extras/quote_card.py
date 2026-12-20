"""A quote card: big quotation marks, the words appearing a few at a time, and who said it."""
DESCRIBE = ("a quote card: the words appear a few at a time under big quote marks, label = who said it ('Tony, "
            "2021'); value = the short quote (their own words, up to ~16 words): a key thing someone said")
KIND = "quote_card"
SFX = "paper"
DEMO = {"value": "I gave myself one weekend to build it.", "label": "Tony, 2021"}


def draw(ctx, show, u):
    from engine.extras import kit as K
    q = K.value(show, 120) or K.label(show) or "..."
    who = K.label(show, 40) if K.value(show) else ""
    x0, y0, w, h = 170, 130, 1260, 620
    k = K.seg(u, 0.0, 0.2)
    ctx.save()
    ctx.translate(800, 450)
    ctx.rotate(-0.02 * (1 - k))
    ctx.translate(-800, -450)
    K.shadow(ctx, x0, y0, w, h, 40)
    K.rrect(ctx, x0, y0, w, h, 40)
    K.fill_stroke(ctx, K.PAPER, 8)
    ctx.rectangle(x0 + 60, y0 + 40, 14, h - 80)
    ctx.set_source_rgb(*K.GOLD)
    ctx.fill()
    K.text(ctx, "\u201c", x0 + 150, y0 + 230, 280, K.GOLD)
    words = q.split()
    size = 76
    lines = K.wrap(ctx, q, size, w - 300)
    while len(lines) > 4 and size > 40:
        size -= 6
        lines = K.wrap(ctx, q, size, w - 300)
    lines = lines[:5]
    shown = int(len(words) * K.lin(u, 0.1, 0.7) + 0.999)
    count = 0
    ytop = y0 + h / 2 - (len(lines) - 1) * size * 0.62 + size * 0.35 - (25 if who else 0)
    for i, ln in enumerate(lines):
        lw = ln.split()
        vis = " ".join(lw[:max(0, shown - count)])
        count += len(lw)
        if vis:
            K.text(ctx, vis, x0 + 220, ytop + i * size * 1.24, size, K.INK, align="left")
    if who and u > 0.6:
        ctx.push_group()
        s = "\u2014 " + who
        K.text(ctx, s, x0 + w - 70, y0 + h - 60, K.fit(ctx, s, 52, w - 300), K.TEAL, align="right")
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(K.seg(u, 0.6, 0.8))
    ctx.restore()
