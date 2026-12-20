"""Freeze-frame: the picture stops, goes pale with a white border, and a label sticker slaps on."""
DESCRIBE = ("freeze-frame: the picture stops, drains of colour inside a white border and a sticker slaps on "
            "(effects {line: {\"name\": \"freeze_frame\", \"label\": \"Yep, that's me\"}}): introducing someone, 'how "
            "did I get here', a funny pause")
EFFECT = "freeze_frame"
SFX = "record_scratch"
HOLD = 0.12


def draw(ctx, t, u, fw, fh, label=""):
    import cairocffi as cairo
    from engine.extras import kit as K
    if u < HOLD:
        return
    k = K.seg(u, HOLD, HOLD + 0.05)
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_HSL_SATURATION)
    ctx.set_source_rgba(0.5, 0.5, 0.5, 0.75 * k)
    ctx.paint()
    ctx.restore()
    ctx.set_source_rgba(1, 0.97, 0.9, 0.10 * k)
    ctx.paint()
    s = min(fw, fh) / 1080
    b = 22 * s
    ctx.rectangle(0, 0, fw, fh)
    ctx.rectangle(b, b, fw - 2 * b, fh - 2 * b)
    ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    ctx.set_source_rgba(1, 1, 1, k)
    ctx.fill()
    ctx.set_fill_rule(cairo.FILL_RULE_WINDING)
    flash = 0.4 * (1 - K.lin(u, HOLD, HOLD + 0.06))
    if flash > 0:
        ctx.set_source_rgba(1, 1, 1, flash)
        ctx.paint()
    if label:
        p = max(0.01, K.back(K.lin(u, HOLD + 0.03, HOLD + 0.12)))
        size = K.fit(ctx, label, 64 * s, fw * 0.6)
        ctx.select_font_face("Poppins", 0, 1)
        ctx.set_font_size(size)
        w = ctx.text_extents(label)[2] + 70 * s
        h = size * 1.7
        ctx.save()
        ctx.translate(fw * 0.06 + w / 2, fh * 0.12 + h / 2)
        ctx.rotate(-0.06)
        ctx.scale(p, p)
        K.shadow(ctx, -w / 2, -h / 2, w, h, 14 * s)
        K.rrect(ctx, -w / 2, -h / 2, w, h, 14 * s)
        K.fill_stroke(ctx, K.GOLD, 6 * s)
        K.text(ctx, label, 0, size * 0.36, size, K.INK)
        ctx.restore()
