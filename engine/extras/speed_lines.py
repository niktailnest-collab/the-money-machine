"""Comic speed lines rushing in from the edges toward the middle."""
DESCRIBE = "comic speed lines rush in from the frame's edges: urgency, sudden realisation, going fast, excitement"
EFFECT = "speed_lines"
SFX = "swoosh_up"


def draw(ctx, t, u, fw, fh):
    import math
    import random
    from engine.extras import kit as K
    k = K.seg(u, 0.0, 0.1) * (1 - K.seg(u, 0.8, 1.0))
    cx, cy = fw / 2, fh / 2
    R = math.hypot(fw, fh) / 2
    rnd = random.Random(4)
    rot = t * 0.15
    for i in range(70):
        a = i / 70 * 2 * math.pi + rnd.uniform(-0.03, 0.03) + rot
        inner = R * rnd.uniform(0.55, 0.75)
        wid = rnd.uniform(0.006, 0.016)
        ctx.move_to(cx + math.cos(a) * R * 1.05, cy + math.sin(a) * R * 1.05)
        ctx.line_to(cx + math.cos(a - wid) * inner, cy + math.sin(a - wid) * inner)
        ctx.line_to(cx + math.cos(a + wid) * R * 1.05, cy + math.sin(a + wid) * R * 1.05)
        ctx.close_path()
        ctx.set_source_rgba(1, 1, 1, 0.55 * k)
        ctx.fill()
    _ = K
