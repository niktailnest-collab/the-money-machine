"""A turning cartoon globe with pins popping up on it (made-up land shapes, not a real map)."""
DESCRIBE = ("a turning cartoon globe with pins popping up and their names (items = places or countries, up to 5; "
            "value = a total like '40 countries'): customers worldwide, going global, remote team")
KIND = "globe"
SFX = "ding"
DEMO = {"value": "40 countries", "label": "customers in", "items": ["Brazil", "India", "Germany", "Japan"]}


def draw(ctx, show, u):
    import math
    from engine.extras import kit as K
    cx, cy, r = 800, 470, 300
    spin = u * 1.2
    K.ellipse(ctx, cx + 14, cy + 16, r, r)
    ctx.set_source_rgba(0, 0, 0, 0.25)
    ctx.fill()
    K.ellipse(ctx, cx, cy, r, r)
    ctx.set_source_rgb(0.35, 0.66, 0.92)
    ctx.fill()
    ctx.save()
    K.ellipse(ctx, cx, cy, r, r)
    ctx.clip()
    # land: soft blobs on a sphere, moving with the spin (seen side-on, so they squash near the edges)
    blobs = ((0.3, -0.35, 0.55), (1.4, 0.2, 0.7), (2.4, -0.15, 0.45), (3.3, 0.45, 0.5), (4.3, -0.4, 0.6),
             (5.3, 0.1, 0.55), (0.9, 0.6, 0.35))
    for lon, lat, size in blobs:
        a = lon + spin
        z = math.cos(a)
        if z < -0.15:
            continue
        x = cx + r * math.sin(a) * math.cos(lat)
        y = cy + r * math.sin(lat)
        rx = r * 0.42 * size * max(0.15, z)
        ry = r * 0.30 * size
        K.ellipse(ctx, x, y, rx, ry)
        K.ellipse(ctx, x + rx * 0.5, y + ry * 0.5, rx * 0.7, ry * 0.8)
        ctx.set_source_rgb(0.45, 0.78, 0.45)
        ctx.fill()
    for i in range(-2, 3):  # latitude lines
        y = cy + r * math.sin(i * 0.5)
        K.ellipse(ctx, cx, y, r * math.cos(i * 0.5), r * 0.06 * math.cos(i * 0.5) + 1)
        ctx.set_source_rgba(1, 1, 1, 0.18)
        ctx.set_line_width(4)
        ctx.stroke()
    g = cairo_shade(ctx, cx, cy, r)
    ctx.set_source(g)
    ctx.paint()
    ctx.restore()
    K.ellipse(ctx, cx, cy, r, r)
    ctx.set_source_rgb(*K.INK)
    ctx.set_line_width(8)
    ctx.stroke()
    places = K.items(show, 5, 22)
    spots = ((-0.42, -0.30), (0.38, -0.42), (-0.12, 0.30), (0.46, 0.22), (0.02, -0.02))
    for i, name in enumerate(places):
        k = K.back(K.lin(u, 0.2 + i * 0.12, 0.34 + i * 0.12))
        if k <= 0:
            continue
        dx, dy = spots[i]
        px, py = cx + dx * r, cy + dy * r + 40
        ctx.save()
        ctx.translate(px, py)
        ctx.scale(k * 0.62, k * 0.62)
        from engine import shows as SH
        SH.pin(ctx, 0, 0, (K.RED, K.GOLD, K.PURPLE, K.ORANGE, K.TEAL)[i % 5])
        ctx.restore()
        side = -1 if dx < 0 else 1
        ctx.push_group()
        K.text(ctx, name, px + side * 52, py - 50, K.fit(ctx, name, 50, 420), K.WHITE,
               align="left" if side > 0 else "right", stroke=8)
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(min(1.0, max(0.0, k)))
    val, lab = K.value(show, 26), K.label(show)
    line = " ".join(x for x in (lab, val) if x)
    if line:
        K.text(ctx, line, 800, 855, K.fit(ctx, line, 64, 1400), K.GOLD, stroke=9)


def cairo_shade(ctx, cx, cy, r):
    import cairocffi as cairo
    g = cairo.RadialGradient(cx - r * 0.35, cy - r * 0.4, r * 0.1, cx, cy, r)
    g.add_color_stop_rgba(0, 1, 1, 1, 0.25)
    g.add_color_stop_rgba(0.6, 1, 1, 1, 0.0)
    g.add_color_stop_rgba(1, 0, 0, 0.2, 0.25)
    return g
