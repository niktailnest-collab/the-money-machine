"""Stacks of banknotes growing taller while the amount counts up."""
DESCRIBE = "stacks of cash grow taller while the value counts up: savings, revenue piling up, money earned over time"
KIND = "money_stack"
SFX = "cash_register"
DEMO = {"value": "$48,000", "label": "saved in one year"}


def draw(ctx, show, u):
    from engine.extras import kit as K
    from engine import shows as SH
    g = K.seg(u, 0.0, 0.75)
    heights = (0.55, 0.85, 1.0, 0.7, 0.4)
    base = 700
    for i, hk in enumerate(heights):
        x = 800 + (i - 2) * 230
        n = max(1, int(round(14 * hk * g)))
        K.ellipse(ctx, x, base + 30, 120, 22)
        ctx.set_source_rgba(0, 0, 0, 0.25)
        ctx.fill()
        for j in range(n):
            y = base - j * 26
            K.rrect(ctx, x - 100, y - 16, 200, 34, 6)
            K.fill_stroke(ctx, K.MONEY if j % 2 == 0 else (0.36, 0.66, 0.38), 5)
            K.rrect(ctx, x - 16, y - 14, 32, 30, 3)  # the paper band round each bundle
            ctx.set_source_rgb(0.96, 0.86, 0.52)
            ctx.fill()
        K.bill(ctx, x, base - n * 26 - 12, 200, 0.0)  # the top note, with its $ sign
    val = K.value(show, 20)
    if val:
        s = SH.counting(val, K.lin(u, 0.0, 0.8))
        K.text(ctx, s, 800, 200, K.fit(ctx, s, 150, 1300), K.GOLD, stroke=14)
    lab = K.label(show)
    if lab:
        K.text(ctx, lab, 800, 830, K.fit(ctx, lab, 64, 1400), K.WHITE, stroke=9)
    if u > 0.75:
        for i in range(7):
            a = K.lin(u, 0.75 + i * 0.02, 0.95)
            K.sparkle(ctx, 300 + i * 170, 330 + (i * 97) % 160, 30 * (1 - abs(2 * a - 1)), K.GOLD)
