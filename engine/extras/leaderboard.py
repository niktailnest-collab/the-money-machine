"""A ranking board: rows slide in, and the story's entry climbs to its place."""
DESCRIBE = ("a ranking board (items = names in final order, best first; value = the one that climbs, else the "
            "first): beating competitors, top of a chart, rising up a list")
KIND = "leaderboard"
SFX = "swoosh_up"
DEMO = {"label": "Top apps this week", "value": "Our app", "items": ["Our app", "Big Corp", "Old Tool", "Rival X",
                                                                     "Another"]}


def draw(ctx, show, u):
    from engine.extras import kit as K
    names = K.items(show, 5, 26) or ["You", "Them"]
    hero = K.value(show, 26)
    hi = next((i for i, n in enumerate(names) if hero and n.lower() == hero.lower()), 0)
    n = len(names)
    lab = K.label(show)
    top = 150 if lab else 110
    if lab:
        K.text(ctx, lab, 800, 105, K.fit(ctx, lab, 60, 1400), K.WHITE, stroke=8)
    row_h = min(140, (840 - top) / n)
    climb = K.seg(u, 0.35, 0.85)
    start = n - 1  # the hero starts at the bottom and climbs to its rank
    order = [i for i in range(n) if i != hi]
    for i, name in enumerate(names):
        k = K.seg(u, 0.03 * i, 0.25 + 0.03 * i)
        if i == hi:
            pos = start + (hi - start) * climb
        else:  # the others shift down one place while the hero passes them
            j = order.index(i)
            before_pos = j
            after_pos = j + (1 if j >= hi else 0)
            pos = before_pos + (after_pos - before_pos) * climb
        y = top + pos * row_h
        x = 230 + (1 - k) * -300
        ctx.push_group()
        col = K.GOLD if i == hi else K.PAPER
        K.shadow(ctx, x, y, 1140, row_h - 20, 22, 0.25)
        K.rrect(ctx, x, y, 1140, row_h - 20, 22)
        K.fill_stroke(ctx, col, 6)
        rank = int(round(pos)) + 1
        K.ellipse(ctx, x + 70, y + (row_h - 20) / 2, 42, 42)
        K.fill_stroke(ctx, K.NAVY if i != hi else K.RED, 5)
        K.text(ctx, str(rank), x + 70, y + (row_h - 20) / 2 + 17, 48, K.WHITE)
        K.text(ctx, name, x + 140, y + (row_h - 20) / 2 + 20, K.fit(ctx, name, 56, 900), K.INK, align="left")
        if i == hi and climb > 0.05 and climb < 0.98:  # an up arrow while it climbs
            K.arrow(ctx, x + 1080, y + row_h - 40, x + 1080, y + 10, K.GREEN, 14, 36)
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(k)
    if climb >= 0.98:
        y = top + hi * row_h
        for j in range(3):
            K.sparkle(ctx, 1320 + j * 40, y + 10 + j * 30, 26 - j * 6, K.GOLD)
