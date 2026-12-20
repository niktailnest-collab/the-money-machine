"""A generic phone whose screen fills with notification banners, one sliding in after another."""
DESCRIBE = ("a phone lights up with notification banners sliding in (items = each message, e.g. 'New order: $49'; "
            "value = a count badge): sales coming in, messages piling up, going viral")
KIND = "notification"
SFX = "ding"
DEMO = {"value": "127", "label": "the first morning", "items": ["New order: $49", "New order: $49", "New sign-up",
                                                                "New order: $99"]}


def draw(ctx, show, u):
    from engine.extras import kit as K
    msgs = K.items(show, 4, 30) or [K.value(show) or "New message"]
    px, pw = 610, 380
    sx, sy, sw, sh = K.phone(ctx, px, 50, pw, screen=(0.16, 0.20, 0.32))
    K.rrect(ctx, sx + 100, sy + 70, sw - 200, 16, 8)  # the lock screen's clock bar
    ctx.set_source_rgba(1, 1, 1, 0.35)
    ctx.fill()
    icons = (K.GREEN, K.TEAL, K.GOLD, K.PURPLE)
    bw, bh = 760, 128
    for i, m in enumerate(msgs):  # banners wider than the phone, newest on top, older ones pushed down
        k = K.seg(u, 0.06 + i * 0.16, 0.22 + i * 0.16)
        if k <= 0:
            continue
        pushed = sum(K.seg(u, 0.06 + j * 0.16, 0.22 + j * 0.16) for j in range(i + 1, len(msgs)))
        y = 150 + pushed * (bh + 22) - (1 - k) * 70
        x = 800 - bw / 2
        ctx.push_group()
        K.shadow(ctx, x, y, bw, bh, 28, 0.3)
        K.rrect(ctx, x, y, bw, bh, 28)
        K.fill_stroke(ctx, (0.98, 0.98, 1.0), 5)
        K.rrect(ctx, x + 22, y + 24, 80, 80, 20)  # a generic app square (no real app)
        ctx.set_source_rgb(*icons[i % 4])
        ctx.fill()
        K.text(ctx, "$" if "$" in m else "!", x + 62, y + 82, 54, K.WHITE)
        K.text(ctx, m, x + 128, y + 80, K.fit(ctx, m, 50, bw - 170), K.INK, align="left")
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(k)
    val = K.value(show, 8)
    if val and K.number(val) is not None and u > 0.2:  # a red badge with the count
        k = K.back(K.lin(u, 0.2, 0.4))
        ctx.save()
        ctx.translate(px + pw - 6, 66)
        ctx.scale(k, k)
        r = 48 + 14 * max(0, len(val) - 2)
        K.rrect(ctx, -r, -48, 2 * r, 96, 48)
        K.fill_stroke(ctx, K.RED, 6)
        K.text(ctx, val, 0, 18, 52, K.WHITE)
        ctx.restore()
    lab = K.label(show)
    if lab:
        K.text(ctx, lab, 800, 855, K.fit(ctx, lab, 58, 1400), K.WHITE, stroke=8)
