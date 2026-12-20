"""A fan of banknotes."""
DESCRIBE = "a fan of banknotes held up: getting paid, the first real money, a bribe-free bonus"
PROP = "cash_fan"
SFX = "cash_register"


def draw(ctx, x, y, scale, t):
    from engine.extras import kit as K
    for i, a in enumerate((-0.5, -0.17, 0.17, 0.5)):
        ctx.save()
        ctx.translate(x, y + 30 * scale)
        ctx.rotate(a)
        K.bill(ctx, 0, -40 * scale, 105 * scale, 1.5708)
        ctx.restore()
