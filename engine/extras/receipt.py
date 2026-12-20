"""A paper receipt printing out line by line, with a total stamped at the bottom."""
DESCRIBE = ("a paper receipt prints out line by line (items 'Hosting $20'), total = value: costs, a price "
            "breakdown, what something really cost")
KIND = "receipt"
SFX = "cash_register"
DEMO = {"value": "$85", "label": "Monthly costs", "items": ["Hosting $20", "AI API $45", "Domain $2", "Email $18"]}


def draw(ctx, show, u):
    import math
    from engine.extras import kit as K
    rows = [K.price(it) for it in K.items(show, 5, 32)] or [("Total", K.value(show))]
    title = K.label(show, 28) or "Receipt"
    total = K.value(show, 16)
    n = len(rows)
    w, x0 = 620, 490
    row_h = 74
    full = 200 + n * row_h + (150 if total else 40)
    h = full * K.seg(u, 0.0, 0.55)  # the paper feeds out of the printer slot
    top = 95
    # the printer slot
    K.shadow(ctx, x0 - 50, top - 40, w + 100, 64, 30)
    K.rrect(ctx, x0 - 50, top - 40, w + 100, 64, 30)
    K.fill_stroke(ctx, K.NAVY, 6)
    K.rrect(ctx, x0 - 10, top - 12, w + 20, 14, 7)
    ctx.set_source_rgb(0.02, 0.03, 0.06)
    ctx.fill()
    if h < 4:
        return
    ctx.save()
    ctx.rectangle(x0 - 20, top, w + 40, min(h, 860 - top))
    ctx.clip()
    # paper with a zig-zag torn bottom edge
    y1 = top + full
    ctx.move_to(x0, top)
    ctx.line_to(x0 + w, top)
    ctx.line_to(x0 + w, y1)
    teeth = 14
    for i in range(teeth * 2 + 1):
        ctx.line_to(x0 + w - i * w / (teeth * 2), y1 + (14 if i % 2 else 0))
    ctx.close_path()
    K.fill_stroke(ctx, K.PAPER, 6)
    K.text(ctx, title.upper(), x0 + w / 2, top + 80, K.fit(ctx, title.upper(), 46, w - 80), K.INK)
    ctx.set_source_rgba(*K.INK, 0.35)
    ctx.set_line_width(4)
    ctx.set_dash([14, 10])
    ctx.move_to(x0 + 36, top + 120)
    ctx.line_to(x0 + w - 36, top + 120)
    ctx.stroke()
    ctx.set_dash([])
    for i, (name, price) in enumerate(rows):
        k = K.seg(u, 0.12 + i * 0.09, 0.24 + i * 0.09)
        if k <= 0:
            continue
        y = top + 180 + i * row_h
        ctx.push_group()
        size = K.fit(ctx, name, 40, w - 260 if price else w - 80)
        K.text(ctx, name, x0 + 40, y, size, K.INK, align="left", bold=False)
        if price:
            K.text(ctx, price, x0 + w - 40, y, 40, K.INK, align="right")
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(k)
    if total:
        k = K.seg(u, 0.62, 0.8)
        y = top + 180 + n * row_h
        ctx.set_source_rgba(*K.INK, 0.8 * k)
        ctx.set_line_width(5)
        ctx.move_to(x0 + 36, y - 30)
        ctx.line_to(x0 + w - 36, y - 30)
        ctx.stroke()
        ctx.push_group()
        K.text(ctx, "TOTAL", x0 + 40, y + 40, 46, K.INK, align="left")
        K.text(ctx, total, x0 + w - 40, y + 44, K.fit(ctx, total, 64, 300), K.RED, align="right")
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(k)
    ctx.restore()
    if total and u > 0.78:  # a stamp lands
        k = K.back(K.lin(u, 0.78, 0.92))
        ctx.save()
        ctx.translate(x0 + w + 110, top + 260)
        ctx.rotate(-0.25)
        ctx.scale(1.6 - 0.6 * k, 1.6 - 0.6 * k)
        ctx.push_group()
        K.rrect(ctx, -110, -50, 220, 100, 18)
        ctx.set_source_rgb(*K.RED)
        ctx.set_line_width(9)
        ctx.stroke()
        K.text(ctx, "PAID", 0, 22, 58, K.RED)
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(min(1.0, K.lin(u, 0.78, 0.84)) * 0.95)
        ctx.restore()
    _ = math
