"""Bars growing side by side to compare amounts."""
DESCRIBE = ("bars grow side by side to compare amounts (items = 'Name $3k' each, 2-5 of them; the biggest is "
            "highlighted): comparing incomes, prices, options, before vs after numbers")
KIND = "compare_bars"
SFX = "swoosh_up"
DEMO = {"label": "Monthly income", "items": ["Day job $4k", "Freelance $2.5k", "The app $11k"]}


def draw(ctx, show, u):
    from engine.extras import kit as K
    rows = [K.price(it) for it in K.items(show, 5, 30)]
    rows = [(n or "?", p) for n, p in rows if n or p] or [("A", "1"), ("B", "2")]
    vals = [K.number(p) for _, p in rows]
    known = [v for v in vals if v is not None and v > 0]
    top = max(known) if known else 1.0
    vals = [v if v is not None and v > 0 else top * 0.5 for v in vals]
    n = len(rows)
    lab = K.label(show)
    if lab:
        K.text(ctx, lab, 800, 110, K.fit(ctx, lab, 62, 1400), K.WHITE, stroke=8)
    base, height = 720, 500
    bw = min(220, 1100 / n - 60)
    gap = (1300 - n * bw) / max(1, n - 1) if n > 1 else 0
    gap = min(gap, 180)
    x0 = 800 - (n * bw + (n - 1) * gap) / 2
    ctx.move_to(170, base)
    ctx.line_to(1430, base)
    ctx.set_source_rgb(*K.WHITE)
    ctx.set_line_width(8)
    ctx.set_line_cap(1)
    ctx.stroke()
    best = vals.index(max(vals))
    for i, ((name, price), v) in enumerate(zip(rows, vals)):
        g = K.seg(u, 0.1 + i * 0.08, 0.7 + i * 0.05)
        h = max(8, height * v / top * g)
        x = x0 + i * (bw + gap)
        col = K.GOLD if i == best else K.PALETTE[(i + 1) % 4] if i != best else K.GOLD
        col = K.GOLD if i == best else (K.TEAL, K.SKY, K.PURPLE, K.GREY)[i % 4]
        K.shadow(ctx, x, base - h, bw, h, 18, 0.2)
        K.rrect(ctx, x, base - h, bw, h + 18, 18)
        ctx.save()
        ctx.rectangle(x - 10, 0, bw + 20, base)
        ctx.clip()
        K.rrect(ctx, x, base - h, bw, h + 18, 18)
        K.fill_stroke(ctx, col, 6)
        ctx.restore()
        if price and g > 0.5:
            ctx.push_group()
            K.text(ctx, price, x + bw / 2, base - h - 26, K.fit(ctx, price, 66, bw + gap * 0.8), K.WHITE, stroke=9)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(K.seg(g, 0.5, 1.0))
        K.text(ctx, name, x + bw / 2, base + 76, K.fit(ctx, name, 48, bw + gap * 0.85), K.WHITE, stroke=7)
