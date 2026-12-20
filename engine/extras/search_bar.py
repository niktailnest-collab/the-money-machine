"""A generic search box: the words type themselves in, then results pop up under it."""
DESCRIBE = ("a generic search box: value = the words typed in (letter by letter), items = result lines popping up "
            "under it (optional): searching for an idea, researching, finding a gap in the market")
KIND = "search_bar"
SFX = "typing_burst"
DEMO = {"value": "how to get first customers", "items": ["0 good answers", "Forum post from 2015", "Ad: buy leads"]}


def draw(ctx, show, u):
    import math
    from engine.extras import kit as K
    q = K.value(show, 60) or K.label(show) or "..."
    res = K.items(show, 4, 34) if isinstance(show.get("items"), list) else []
    lab = K.label(show) if K.value(show) else ""
    y = 220 if res else 360
    if lab:
        K.text(ctx, lab, 800, y - 70, K.fit(ctx, lab, 58, 1400), K.WHITE, stroke=8)
    K.shadow(ctx, 170, y, 1260, 140, 70)
    K.rrect(ctx, 170, y, 1260, 140, 70)
    K.fill_stroke(ctx, K.WHITE, 7)
    K.ellipse(ctx, 260, y + 62, 30, 30)  # magnifier
    ctx.set_source_rgb(*K.INK)
    ctx.set_line_width(9)
    ctx.stroke()
    ctx.move_to(282, y + 84)
    ctx.line_to(306, y + 108)
    ctx.set_line_cap(1)
    ctx.set_line_width(12)
    ctx.stroke()
    n = int(len(q) * K.lin(u, 0.05, 0.5) + 0.999)
    typed = q[:n]
    size = K.fit(ctx, q, 60, 1000)
    w = K.text(ctx, typed, 350, y + 90, size, K.INK, align="left", bold=False) if typed else 0
    if u < 0.55 or int(u * 6) % 2 == 0:  # the cursor (blinks slowly once typed)
        ctx.rectangle(354 + w, y + 36, 6, 70)
        ctx.set_source_rgb(*K.TEAL)
        ctx.fill()
    K.rrect(ctx, 1250, y + 25, 150, 90, 45)  # the search button
    K.fill_stroke(ctx, K.TEAL, 5)
    K.arrow(ctx, 1290, y + 70, 1360, y + 70, K.WHITE, 10, 26)
    for i, r in enumerate(res):
        k = K.seg(u, 0.55 + i * 0.1, 0.68 + i * 0.1)
        if k <= 0:
            continue
        yy = y + 190 + i * 130 + (1 - k) * 30
        ctx.push_group()
        K.rrect(ctx, 230, yy, 1140, 105, 24)
        K.fill_stroke(ctx, K.PAPER, 5)
        K.rrect(ctx, 265, yy + 30, 46, 46, 10)
        ctx.set_source_rgb(*K.PALETTE[i % len(K.PALETTE)])
        ctx.fill()
        K.text(ctx, r, 340, yy + 68, K.fit(ctx, r, 48, 980), K.INK, align="left")
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(k)
    _ = math
