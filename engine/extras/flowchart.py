"""A simple flowchart: boxes appear one after another, joined by arrows."""
DESCRIBE = ("a simple flowchart: 2-5 boxes appear in turn joined by arrows (items = the stages, e.g. ['Idea', "
            "'Prototype', 'First sale']): how a system or process works, a pipeline, cause and effect")
KIND = "flowchart"
SFX = "click"
DEMO = {"label": "How the app makes money", "items": ["Free trial", "Hits the limit", "Upgrades", "$20 a month"]}


def draw(ctx, show, u):
    from engine.extras import kit as K
    steps = K.items(show, 5, 28) or [K.value(show) or "Start", "Finish"]
    if len(steps) == 1:
        steps.append("Result")
    n = len(steps)
    lab = K.label(show)
    if lab:
        K.text(ctx, lab, 800, 120, K.fit(ctx, lab, 62, 1400), K.WHITE, stroke=8)
    # one row when it fits, else a zig-zag of two rows
    two = n >= 4
    cols = (n + 1) // 2 if two else n
    bw = min(400, (1440 - (cols - 1) * 110) / cols)
    bh = 190
    pos = []
    for i in range(n):
        r, c = (i // cols, i % cols) if two else (0, i)
        if two and r == 1:  # the second row runs back right to left, so the arrows flow
            c = cols - 1 - c
        x = 800 - (cols * bw + (cols - 1) * 110) / 2 + c * (bw + 110)
        y = (260 if two else 360) + r * 300
        pos.append((x, y))
    for i in range(n):
        k = K.seg(u, i * 0.8 / n, i * 0.8 / n + 0.14)
        if k <= 0:
            continue
        x, y = pos[i]
        if i and k > 0.15:  # the arrow from the box before
            px, py = pos[i - 1]
            if abs(py - y) < 1:
                a0 = (px + bw + 12, y + bh / 2) if x > px else (px - 12, y + bh / 2)
                a1 = (x - 12, y + bh / 2) if x > px else (x + bw + 12, y + bh / 2)
            else:
                a0, a1 = (px + bw / 2, py + bh + 12), (x + bw / 2, y - 12)
            ax = a0[0] + (a1[0] - a0[0]) * k
            ay = a0[1] + (a1[1] - a0[1]) * k
            K.arrow(ctx, a0[0], a0[1], ax, ay, K.GOLD, 14, 36)
        ctx.save()
        ctx.translate(x + bw / 2, y + bh / 2)
        s = K.back(K.lin(u, i * 0.8 / n + 0.05, i * 0.8 / n + 0.2))
        ctx.scale(max(0.01, s), max(0.01, s))
        col = K.PALETTE[i % len(K.PALETTE)]
        K.shadow(ctx, -bw / 2, -bh / 2, bw, bh, 30)
        K.rrect(ctx, -bw / 2, -bh / 2, bw, bh, 30)
        K.fill_stroke(ctx, K.PAPER, 7)
        K.rrect(ctx, -bw / 2, -bh / 2, 26, bh, 13)
        ctx.set_source_rgb(*col)
        ctx.fill()
        lines = K.wrap(ctx, steps[i], 50, bw - 70)[:2]
        size = min(K.fit(ctx, ln, 50, bw - 70) for ln in lines) if lines else 50
        for j, ln in enumerate(lines):
            K.text(ctx, ln, 12, (j - (len(lines) - 1) / 2) * size * 1.15 + size * 0.36, size, K.INK)
        ctx.restore()
