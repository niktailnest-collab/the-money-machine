"""A pie chart that fills in slice by slice, with a big percentage."""
DESCRIBE = ("a pie chart fills in (value = one share like '62%'; or items = 'Name 40%' slices): a share of "
            "revenue, of users, of time, how a budget splits")
KIND = "pie_chart"
SFX = "swoosh_up"
DEMO = {"label": "of revenue from one feature", "value": "62%"}


def draw(ctx, show, u):
    import math
    from engine.extras import kit as K
    rows = [K.price(str(it)) for it in show.get("items")[:5]] if isinstance(show.get("items"), list) else []
    rows = [(n, K.number(p)) for n, p in rows if K.number(p) is not None and K.number(p) > 0]
    val = K.value(show, 14)
    if not rows:
        v = K.number(val)
        v = min(100.0, max(0.0, v)) if v is not None and "%" in val else 50.0
        rows = [(val or "", v), ("", 100 - v)]
        single = True
    else:
        single = False
    total = sum(v for _, v in rows) or 1.0
    cx, cy, r = (560 if not single else 800), 470, 290
    g = K.seg(u, 0.05, 0.8)
    K.ellipse(ctx, cx + 12, cy + 14, r, r)
    ctx.set_source_rgba(0, 0, 0, 0.25)
    ctx.fill()
    K.ellipse(ctx, cx, cy, r, r)
    K.fill_stroke(ctx, (0.86, 0.87, 0.91), 8)
    a0 = -math.pi / 2
    cols = (K.GOLD, K.TEAL, K.RED, K.PURPLE, K.SKY) if not single else (K.GOLD, (0.86, 0.87, 0.91))
    for i, (name, v) in enumerate(rows):
        sweep = 2 * math.pi * v / total
        a1 = a0 + sweep * min(1.0, max(0.0, g * len(rows) - i)) if not single else a0 + sweep * g
        if single and i:
            break
        if a1 > a0 + 0.001:
            out = 18 if i == 0 and g >= 1 else 0
            mx, my = math.cos(a0 + sweep / 2) * out, math.sin(a0 + sweep / 2) * out
            ctx.move_to(cx + mx, cy + my)
            ctx.arc(cx + mx, cy + my, r, a0, a1)
            ctx.close_path()
            K.fill_stroke(ctx, cols[i % len(cols)], 7)
        a0 += sweep
    if single:
        n = K.number(val)
        s = f"{round((n or 0) * g)}%" if n is not None and "%" in val else val
        K.text(ctx, s, cx, cy + 50, K.fit(ctx, s, 150, 420), K.WHITE, stroke=14)
    else:
        for i, (name, v) in enumerate(rows):
            y = 250 + i * 110
            k = K.seg(u, 0.1 + i * 0.12, 0.3 + i * 0.12)
            ctx.push_group()
            K.rrect(ctx, 940, y - 40, 56, 56, 12)
            K.fill_stroke(ctx, cols[i % len(cols)], 5)
            pct = f"{round(100 * v / total)}%"
            K.text(ctx, f"{name} {pct}".strip(), 1030, y + 2, K.fit(ctx, f"{name} {pct}", 54, 520), K.WHITE,
                   align="left", stroke=7)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(k)
    lab = K.label(show)
    if lab:
        K.text(ctx, lab, 800, 860, K.fit(ctx, lab, 62, 1400), K.WHITE, stroke=8)
