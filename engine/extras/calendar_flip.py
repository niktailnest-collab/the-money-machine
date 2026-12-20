"""Calendar pages flipping fast, then landing on a day."""
DESCRIBE = ("calendar pages flip by and land (value = where it lands: 'Day 30' counts the days, or 'March 3'; "
            "items = [from, to] for two dates): time passing, a deadline, days of work")
KIND = "calendar_flip"
SFX = "paper"
DEMO = {"value": "Day 30", "label": "of building every night"}


def _page(ctx, x, y, w, h, top_text, big, k=1.0):
    from engine.extras import kit as K
    K.rrect(ctx, x, y, w, h, 30)
    K.fill_stroke(ctx, K.PAPER, 8)
    ctx.save()
    K.rrect(ctx, x, y, w, h, 30)
    ctx.clip()
    ctx.rectangle(x, y, w, 130)
    ctx.set_source_rgb(*K.RED)
    ctx.fill()
    ctx.restore()
    K.text(ctx, top_text, x + w / 2, y + 88, K.fit(ctx, top_text, 56, w - 60), K.WHITE)
    K.text(ctx, big, x + w / 2, y + h * 0.68, K.fit(ctx, big, 200 if len(big) <= 3 else 130, w - 70), K.INK)
    for i in range(2):  # the rings
        K.rrect(ctx, x + w * (0.3 + 0.4 * i) - 12, y - 34, 24, 70, 12)
        K.fill_stroke(ctx, (0.6, 0.62, 0.68), 5)


def draw(ctx, show, u):
    import re
    from engine.extras import kit as K
    val = K.value(show, 24)
    it = K.items(show, 2, 24)
    w, h, x, y = 520, 560, 540, 170
    m = re.match(r"^\s*(day|week|month|year)s?\s+(\d{1,4})\s*$", val, re.I)
    flips = 8
    g = K.seg(u, 0.0, 0.75)
    step = min(flips, int(g * flips))
    frac = g * flips - step

    def page(i):  # (top words, big words) of page i of the flips
        if m:  # 'Day 30': counts up to it
            return m.group(1).upper(), str(max(1, round(int(m.group(2)) * i / flips)))
        if len(it) >= 2:
            return ("FROM", it[0]) if i < flips else ("TO", it[1])
        return ("", "...") if i < flips else ("", val or "Today")
    for i in range(3, 0, -1):  # pages beneath (a stack)
        K.rrect(ctx, x + i * 8, y + i * 10, w, h, 30)
        K.fill_stroke(ctx, (0.85, 0.85, 0.82), 6)
    flipping = step < flips and frac > 0.05
    _page(ctx, x, y, w, h, *page(step + 1 if flipping else step))
    if flipping:  # the current page flips up and away, showing the next
        ctx.save()
        ctx.translate(x + w / 2, y)
        ctx.scale(1, max(0.02, 1 - frac))
        ctx.translate(-(x + w / 2), -y)
        ctx.push_group()
        _page(ctx, x, y, w, h, *page(step))
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(1 - frac * 0.5)
        ctx.restore()
    lab = K.label(show)
    if lab:
        K.text(ctx, lab, 800, 860, K.fit(ctx, lab, 60, 1400), K.WHITE, stroke=8)
