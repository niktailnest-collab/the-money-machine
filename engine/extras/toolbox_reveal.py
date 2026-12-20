"""A desk drawer slides open and a generic tool box rises out of it, with its spec sheet beside it."""
DESCRIBE = ("a drawer slides open, a glowing generic tool box rises out (label = the tool's name) and a spec sheet "
            "lists what it does (items, up to 4): the moment someone picks up the AI tool they will use")
KIND = "toolbox_reveal"
SFX = "swoosh_up"
DEMO = {"label": "The writing assistant", "items": ["Drafts in seconds", "Free plan", "Works in any language"]}


def draw(ctx, show, u):
    import math
    from engine.extras import kit as K
    name = K.label(show, 30) or K.value(show, 30) or "The new tool"
    specs = K.items(show, 4, 30) if isinstance(show.get("items"), list) else []
    cx = 520 if specs else 800
    # the desk front and its drawer
    K.rrect(ctx, cx - 380, 560, 760, 300, 18)
    K.fill_stroke(ctx, (0.55, 0.38, 0.25), 7)
    out = K.seg(u, 0.0, 0.25)
    K.rrect(ctx, cx - 250, 640 - 0, 500, 150, 12)  # the drawer's dark opening
    ctx.set_source_rgb(0.18, 0.12, 0.09)
    ctx.fill()
    rise = K.back(K.lin(u, 0.2, 0.5))
    if rise > 0:  # the glow and the box rising out
        ctx.save()
        ctx.rectangle(0, 0, 1600, 655 + 60 * out)
        ctx.clip()
        for i in range(10):
            a = -math.pi / 2 + (i - 4.5) * 0.18
            ctx.move_to(cx, 640)
            ctx.line_to(cx + math.cos(a - 0.05) * 520, 640 + math.sin(a - 0.05) * 520)
            ctx.line_to(cx + math.cos(a + 0.05) * 520, 640 + math.sin(a + 0.05) * 520)
            ctx.close_path()
            ctx.set_source_rgba(*K.GOLD, 0.16 * min(1.0, rise))
            ctx.fill()
        by = 640 - 330 * rise
        K.shadow(ctx, cx - 160, by, 320, 220, 30)
        K.rrect(ctx, cx - 160, by, 320, 220, 30)
        K.fill_stroke(ctx, K.TEAL, 8)
        K.rrect(ctx, cx - 60, by - 40, 120, 60, 18)  # handle
        ctx.set_source_rgb(*K.INK)
        ctx.set_line_width(12)
        ctx.stroke()
        K.sparkle(ctx, cx, by + 105, 62, K.WHITE)
        K.sparkle(ctx, cx + 95, by + 60, 26, K.GOLD)
        ctx.restore()
    # the drawer front, pulled toward us
    K.rrect(ctx, cx - 270 - 20 * out, 625 + 60 * out, 540 + 40 * out, 150, 14)
    K.fill_stroke(ctx, (0.66, 0.47, 0.32), 7)
    K.rrect(ctx, cx - 70, 680 + 60 * out, 140, 26, 13)
    K.fill_stroke(ctx, (0.85, 0.80, 0.70), 5)
    k = K.seg(u, 0.45, 0.62)
    if k > 0:  # its name on a ribbon above
        ctx.push_group()
        size = K.fit(ctx, name, 60, 640)
        K.text(ctx, name, cx, 120, size, K.WHITE, stroke=9)
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(k)
    if specs:  # the spec sheet slides in from the right
        k = K.seg(u, 0.5, 0.7)
        if k <= 0:
            return
        x = 940 + (1 - k) * 60
        h = 140 + len(specs) * 105
        ctx.save()
        ctx.push_group()
        ctx.translate(x + 280, 180 + h / 2)
        ctx.rotate(0.03)
        ctx.translate(-(x + 280), -(180 + h / 2))
        K.shadow(ctx, x, 180, 560, h, 22)
        K.rrect(ctx, x, 180, 560, h, 22)
        K.fill_stroke(ctx, K.PAPER, 7)
        K.text(ctx, "SPEC SHEET", x + 280, 250, 46, K.TEAL)
        for i, sp in enumerate(specs):
            kk = K.seg(u, 0.62 + i * 0.07, 0.72 + i * 0.07)
            y = 330 + i * 105
            ctx.push_group()
            K.ellipse(ctx, x + 60, y - 14, 24, 24)
            K.fill_stroke(ctx, K.GREEN, 4)
            ctx.move_to(x + 48, y - 14)
            ctx.line_to(x + 57, y - 4)
            ctx.line_to(x + 73, y - 26)
            ctx.set_source_rgb(*K.WHITE)
            ctx.set_line_width(6)
            ctx.stroke()
            K.text(ctx, sp, x + 100, y, K.fit(ctx, sp, 42, 430), K.INK, align="left")
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(kk)
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(k)
        ctx.restore()
