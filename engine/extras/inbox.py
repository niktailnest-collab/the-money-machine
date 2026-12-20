"""An envelope with a red badge counting up, and inbox rows stacking beside it."""
DESCRIBE = ("an inbox: an envelope with a red badge counting up to value ('1,200'), rows of mail stacking (items "
            "= subjects, optional): emails flooding in, sign-ups, replies, a waitlist")
KIND = "inbox"
SFX = "ding"
DEMO = {"value": "1,200", "label": "sign-ups in a week", "items": ["Can I try it?", "Take my money", "When is launch?"]}


def draw(ctx, show, u):
    from engine.extras import kit as K
    from engine import shows as SH
    subj = K.items(show, 4, 26)
    g = K.seg(u, 0.0, 0.8)
    ex, ey = 520 if subj else 800, 430
    ctx.save()
    ctx.translate(ex, ey)
    bob = 1 + 0.04 * K.back(K.lin(u, 0.0, 0.3))
    ctx.scale(bob, bob)
    K.shadow(ctx, -230, -150, 460, 300, 26)
    K.rrect(ctx, -230, -150, 460, 300, 26)
    K.fill_stroke(ctx, K.PAPER, 9)
    ctx.move_to(-224, -140)
    ctx.line_to(0, 40)
    ctx.line_to(224, -140)
    ctx.set_source_rgb(*K.INK)
    ctx.set_line_width(9)
    ctx.set_line_join(1)
    ctx.stroke()
    ctx.move_to(-224, 140)
    ctx.line_to(-60, 0)
    ctx.move_to(224, 140)
    ctx.line_to(60, 0)
    ctx.set_line_width(6)
    ctx.stroke()
    val = K.value(show, 12)
    s = SH.counting(val, K.lin(u, 0.05, 0.8)) if val else str(int(99 * g))
    size = K.fit(ctx, s, 70, 300)
    ctx.select_font_face("Poppins", 0, 1)
    ctx.set_font_size(size)
    tw = ctx.text_extents(s)[2]
    bw = max(130, tw + 60)
    k = max(0.01, K.back(K.lin(u, 0.0, 0.25)))
    ctx.translate(200, -150)
    ctx.scale(k, k)
    K.rrect(ctx, -bw / 2, -65, bw, 130, 65)
    K.fill_stroke(ctx, K.RED, 8)
    K.text(ctx, s, 0, size * 0.36, size, K.WHITE)
    ctx.restore()
    for i, t in enumerate(subj):
        kk = K.seg(u, 0.15 + i * 0.13, 0.3 + i * 0.13)
        if kk <= 0:
            continue
        x, y = 860 + (1 - kk) * 120, 200 + i * 135
        ctx.push_group()
        K.shadow(ctx, x, y, 600, 110, 22, 0.2)
        K.rrect(ctx, x, y, 600, 110, 22)
        K.fill_stroke(ctx, (0.97, 0.97, 1.0), 5)
        K.ellipse(ctx, x + 55, y + 55, 30, 30)
        ctx.set_source_rgb(*K.PALETTE[i % len(K.PALETTE)])
        ctx.fill()
        K.ellipse(ctx, x + 570, y + 30, 10, 10)
        ctx.set_source_rgb(*K.SKY)
        ctx.fill()
        K.text(ctx, t, x + 105, y + 70, K.fit(ctx, t, 44, 450), K.INK, align="left")
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(kk)
    lab = K.label(show)
    if lab:
        K.text(ctx, lab, 800, 850, K.fit(ctx, lab, 62, 1400), K.WHITE, stroke=8)
