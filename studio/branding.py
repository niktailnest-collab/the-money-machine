"""The channel's own logo and banner (owner's choice, 26 Dec 2026: the yellow version).

    python studio/branding.py <out dir>
        -> channel_picture.png (800x800, reads as a circle), channel_logo.svg (no background) and channel_banner.png (2560x1440; the words
           stay inside YouTube's safe area, 1546x423 in the middle, so they show on phones, computers and TVs)
The mark: a solid M (the machine) with a coin going into its slot (the money); together a person with a head and shoulders. In the banner
the same figures stand side by side as the bars of a chart, some high and some low, and one coin is still in the air.
Yellow belongs to the channel: films never take it as their own colour (reel/direct.py). Never write the name as two letters with an "and"
between them: that is a well-known sweets brand. The earlier cartoon logo is in the git history (before 26 Dec 2026).
"""
import asyncio
import base64
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = os.path.join(ROOT, "reel", "vendor", "mona.woff2")
GROUND, INK, COIN = "#FFC512", "#16130E", "#FFFFFF"
BODY = "M20.500 20H30.800a19.200 19.200 0 0 0 38.400 0H79.500a2.500 2.500 0 0 1 2.500 2.500V81.500a2.500 2.500 0 0 1-2.500 2.500H67.500a2.500 2.500 0 0 1-2.500-2.500V57.500L50 69.500 35 57.500V81.500a2.500 2.500 0 0 1-2.500 2.500H20.500a2.500 2.500 0 0 1-2.500-2.500V22.500A2.500 2.500 0 0 1 20.500 20Z"


def picture(ground=True):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="800" height="800">' + (f'<rect width="100" height="100" fill="{GROUND}"/>' if ground else "")
            + f'<g transform="translate(50 50) scale(.92) translate(-50 -46)"><path fill="{INK}" d="{BODY}"/><circle cx="50" cy="19.5" r="14" fill="{COIN}"/></g></svg>')


W, H = 2560, 1440
SAFE = (507, 508.5, 2053, 931.5)  # what every phone shows (YouTube: 1235 x 338 at 2048 wide)
PITCH, X0 = 154, -95  # so that both edges of the phone's cut fall between two figures
#        far left (computers, TV)   under the name (TV only)                right of the name (phones too)      far right
TOPS = [618, 716, 668, 806,        1022, 976, 1058, 1106, 1040, 1002,        966, 806, 858, 714,        606, 652, 574, 640]
AIR = 13  # this one is still waiting: its coin is in the air


def person(x, top):
    """The mark with legs as long as the bar is high. top = top of the shoulders."""
    k = 128 / 64  # the mark's body is 64 wide
    long = (H + 60 - top) / k
    b = (f"M20.500 20H30.800a19.200 19.200 0 0 0 38.400 0H79.500a2.500 2.500 0 0 1 2.500 2.500V{20 + long:.1f}H65V57.500L50 69.500 35 57.500V{20 + long:.1f}H18V22.500A2.500 2.500 0 0 1 20.500 20Z")
    return x, f'<g transform="translate({x - 18 * k:.1f} {top - 20 * k:.1f}) scale({k})"><path d="{b}" fill="{INK}"/>'


def banner():
    out = []
    for i, top in enumerate(TOPS):
        x, g = person(X0 + i * PITCH, top)
        dy = -50 if i == AIR else 0
        out.append(g + f'<circle cx="50" cy="{19.5 + dy}" r="14" fill="{COIN}"/></g>')
    f = base64.b64encode(open(FONT, "rb").read()).decode()
    css = f'@font-face{{font-family:Mona;src:url(data:font/woff2;base64,{f}) format("woff2");font-weight:200 900;font-stretch:75% 125%}}'
    x0 = 562
    t = 'font:800 156px Mona;font-stretch:112%;letter-spacing:-5.500px'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}"><style>{css}</style><rect width="{W}" height="{H}" fill="{GROUND}"/>' + "".join(out) +
            f'<text x="{x0 - 9}" y="660" fill="{INK}" style="{t}">Money &amp;</text><text x="{x0 - 9}" y="811" fill="{INK}" style="{t}">Machines</text>'
            f'<text x="{x0}" y="880" fill="{INK}" style="font:600 38px Mona;letter-spacing:-.3px">True stories of people building businesses with AI</text></svg>')


async def shoot(items):
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for svg, w, h, path in items:
            pg = await b.new_page(viewport=dict(width=w, height=h))
            await pg.set_content(f'<style>body{{margin:0}}svg{{display:block}}</style>{svg}')
            await pg.evaluate("document.fonts.ready")
            await pg.wait_for_timeout(250)
            await pg.screenshot(path=path)
            await pg.close()
        await b.close()


if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, "channel_logo.svg"), "w").write(picture(False).replace(COIN, GROUND))
    asyncio.run(shoot([(picture(), 800, 800, os.path.join(out, "channel_picture.png")), (banner(), W, H, os.path.join(out, "channel_banner.png"))]))
