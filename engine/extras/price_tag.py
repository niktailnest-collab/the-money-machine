"""A big price tag swinging on its string, the price stamped on it."""
DESCRIBE = ("a big swinging price tag with the price (value = '$29/month'; label = what it is): what they charged, "
            "a price change, how much something costs")
KIND = "price_tag"
SFX = "cash_register"
DEMO = {"value": "$29/mo", "label": "the first price"}


def draw(ctx, show, u):
    import math
    from engine.extras import kit as K
    val = K.value(show, 18) or "$?"
    lab = K.label(show, 40)
    swing = 0.35 * math.exp(-u * 5) * math.cos(u * 22) - 0.06
    ctx.save()
    ctx.translate(800, 90)
    drop = K.back(K.lin(u, 0.0, 0.3))
    ctx.translate(0, -300 * (1 - drop))
    ctx.rotate(swing)
    ctx.move_to(0, 0)  # the string
    ctx.curve_to(-40, 60, 30, 110, 0, 170)
    ctx.set_source_rgb(*K.INK)
    ctx.set_line_width(7)
    ctx.stroke()
    K.ellipse(ctx, 0, 0, 14, 14)
    K.fill_stroke(ctx, K.GREY, 5)
    w, h = 560, 500
    y0 = 170
    ctx.move_to(0, y0)  # the tag: a pointed top, rounded bottom
    ctx.line_to(w / 2, y0 + 120)
    ctx.line_to(w / 2, y0 + h - 40)
    ctx.curve_to(w / 2, y0 + h, w / 2, y0 + h, w / 2 - 40, y0 + h)
    ctx.line_to(-w / 2 + 40, y0 + h)
    ctx.curve_to(-w / 2, y0 + h, -w / 2, y0 + h, -w / 2, y0 + h - 40)
    ctx.line_to(-w / 2, y0 + 120)
    ctx.close_path()
    K.fill_stroke(ctx, K.GOLD, 9)
    K.ellipse(ctx, 0, y0 + 90, 26, 26)
    K.fill_stroke(ctx, (0.30, 0.25, 0.30), 6)
    size = K.fit(ctx, val, 140, w - 80)
    K.text(ctx, val, 0, y0 + 300, size, K.INK)
    if lab:
        K.text(ctx, lab, 0, y0 + 420, K.fit(ctx, lab, 50, w - 90), (0.45, 0.30, 0.05))
    ctx.restore()
