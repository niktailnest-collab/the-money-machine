"""Style test: a polished 2D cartoon character (soft cel shading, glossy eyes,
messy hair, warm brown outlines) drawn fully in code as SVG.

Pose values let it breathe, blink, tilt its head, change expression and talk.
"""
import io
import math
from dataclasses import dataclass

import cairosvg
from PIL import Image

OUT = "#4A2A1E"  # warm dark-brown outline (softer than black)


@dataclass
class Pose2:
    breath: float = 0.0     # 0..1
    tilt: float = 0.0       # degrees
    blink: float = 0.0      # 0 open .. 1 closed
    smile: float = 0.6      # -1..1
    talk: float = 0.0       # 0 closed .. 1 open
    brow: float = 0.0       # -1..1
    look_x: float = 0.0
    look_y: float = 0.0
    sway: float = 0.0       # degrees


SKIN, SKIN_SH, SKIN_HI = "#F7CBA2", "#E5A27A", "#FFE1C4"
HAIR, HAIR_SH, HAIR_HI = "#9C4B22", "#6A2E14", "#CD7A42"
JACKET, JACKET_SH, JACKET_HI = "#F6B53C", "#DD8B22", "#FFD682"
HOOD, HOOD_SH = "#F4EFE7", "#D8CCBE"
PANTS, PANTS_SH = "#6B6E77", "#53565E"
SHOE, SOLE = "#F5F0E7", "#9B8877"


def defs():
    return f"""
<defs>
 <radialGradient id="iris" cx="0.5" cy="0.6" r="0.6">
   <stop offset="0" stop-color="#C9813F"/><stop offset="0.55" stop-color="#7A3E1C"/>
   <stop offset="1" stop-color="#3A1C0E"/></radialGradient>
 <radialGradient id="blush" cx="0.5" cy="0.5" r="0.5">
   <stop offset="0" stop-color="#F0806A" stop-opacity="0.55"/>
   <stop offset="1" stop-color="#F0806A" stop-opacity="0"/></radialGradient>
 <linearGradient id="jacket" x1="0" y1="0" x2="1" y2="1">
   <stop offset="0" stop-color="{JACKET_HI}"/><stop offset="0.45" stop-color="{JACKET}"/>
   <stop offset="1" stop-color="{JACKET_SH}"/></linearGradient>
 <linearGradient id="skin" x1="0" y1="0" x2="1" y2="0">
   <stop offset="0" stop-color="{SKIN_HI}"/><stop offset="0.5" stop-color="{SKIN}"/>
   <stop offset="1" stop-color="#F0B48C"/></linearGradient>
 <linearGradient id="pants" x1="0" y1="0" x2="1" y2="0">
   <stop offset="0" stop-color="#7A7D86"/><stop offset="1" stop-color="{PANTS_SH}"/></linearGradient>
 <radialGradient id="shadow" cx="0.5" cy="0.5" r="0.5">
   <stop offset="0" stop-color="#3A2A22" stop-opacity="0.28"/>
   <stop offset="1" stop-color="#3A2A22" stop-opacity="0"/></radialGradient>
</defs>"""


def legs():
    return f"""
<ellipse cx="400" cy="1322" rx="230" ry="26" fill="url(#shadow)"/>
<path d="M318,860 C312,1000 306,1130 316,1255 L384,1255 C388,1130 392,1000 398,880 Z"
  fill="url(#pants)" stroke="{OUT}" stroke-width="6" stroke-linejoin="round"/>
<path d="M402,880 C410,1000 416,1130 420,1255 L488,1255 C494,1130 490,1000 484,860 Z"
  fill="url(#pants)" stroke="{OUT}" stroke-width="6" stroke-linejoin="round"/>
<path d="M440,900 C452,1010 458,1130 462,1250 L486,1250 C490,1130 486,1000 482,880 Z" fill="{PANTS_SH}" opacity="0.6"/>
<path d="M340,1040 q20,10 40,0 M430,1060 q22,10 44,0" fill="none" stroke="{OUT}" stroke-width="3" opacity="0.5"/>
<rect x="310" y="1228" width="80" height="34" rx="10" fill="#A39182" stroke="{OUT}" stroke-width="5"/>
<rect x="414" y="1228" width="80" height="34" rx="10" fill="#A39182" stroke="{OUT}" stroke-width="5"/>
<path d="M300,1262 C296,1300 300,1316 330,1318 L398,1318 C404,1300 398,1270 386,1262 Z"
  fill="{SHOE}" stroke="{OUT}" stroke-width="6" stroke-linejoin="round"/>
<path d="M418,1262 C406,1270 402,1300 408,1318 L478,1318 C508,1316 512,1300 506,1262 Z"
  fill="{SHOE}" stroke="{OUT}" stroke-width="6" stroke-linejoin="round"/>
<path d="M298,1304 L400,1304 M406,1304 L510,1304" stroke="{SOLE}" stroke-width="9"/>
<path d="M330,1276 l40,0 M440,1276 l40,0" stroke="{OUT}" stroke-width="3" opacity="0.6"/>
"""


def torso(b):
    w = b * 4
    return f"""
<path d="M{292 - w},540 C270,600 270,760 286,880 L514,880 C530,760 530,600 {508 + w},540
  C470,512 330,512 {292 - w},540 Z" fill="url(#jacket)" stroke="{OUT}" stroke-width="6" stroke-linejoin="round"/>
<path d="M360,528 L440,528 L436,872 L364,872 Z" fill="{HOOD}" stroke="{OUT}" stroke-width="5"/>
<path d="M410,540 L436,540 L433,870 L408,870 Z" fill="{HOOD_SH}" opacity="0.7"/>
<path d="M470,560 C500,640 506,780 500,876 L514,880 C528,760 528,620 508,548 Z" fill="{JACKET_SH}" opacity="0.65"/>
<path d="M290,840 L510,840" stroke="{OUT}" stroke-width="4" opacity="0.5"/>
<path d="M300,500 C320,470 480,470 500,500 C520,540 470,575 400,578 C330,575 280,540 300,500 Z"
  fill="{HOOD}" stroke="{OUT}" stroke-width="6"/>
<path d="M330,540 C360,560 440,560 470,540" fill="none" stroke="{HOOD_SH}" stroke-width="10"/>
<path d="M378,560 l-6,70 M422,560 l6,70" stroke="{HOOD_SH}" stroke-width="6" stroke-linecap="round"/>
"""


def arms():
    # crossed arms: upper arms at the sides, forearms folded across the chest
    return f"""
<path d="M286,560 C250,600 250,700 272,760 L330,760 C326,700 330,630 340,590 Z"
  fill="url(#jacket)" stroke="{OUT}" stroke-width="6" stroke-linejoin="round"/>
<path d="M514,560 C550,600 552,700 530,760 L470,760 C474,700 470,630 460,590 Z"
  fill="{JACKET}" stroke="{OUT}" stroke-width="6" stroke-linejoin="round"/>
<path d="M520,600 C540,660 540,720 528,756 L505,756 C512,700 510,650 500,610 Z" fill="{JACKET_SH}" opacity="0.7"/>
<path d="M276,700 C300,668 420,650 506,664 C530,672 534,724 506,736 C420,744 320,752 284,750 C262,744 258,716 276,700 Z"
  fill="{JACKET}" stroke="{OUT}" stroke-width="6" stroke-linejoin="round"/>
<path d="M300,736 C380,740 470,734 506,736 C520,730 528,716 526,706 C500,722 400,724 300,724 Z" fill="{JACKET_SH}" opacity="0.55"/>
<path d="M286,640 C330,622 450,622 516,646 C536,656 536,700 512,706 C440,698 330,700 290,708 C266,700 262,656 286,640 Z"
  fill="url(#jacket)" stroke="{OUT}" stroke-width="6" stroke-linejoin="round"/>
<path d="M330,650 C390,640 450,640 500,652" fill="none" stroke="{JACKET_HI}" stroke-width="7" stroke-linecap="round" opacity="0.8"/>
<path d="M300,690 C360,684 440,684 500,690" fill="none" stroke="{OUT}" stroke-width="3" opacity="0.4"/>
<path d="M486,668 C510,660 530,672 528,690 C524,708 500,708 488,700 Z" fill="{SKIN}" stroke="{OUT}" stroke-width="5"/>
<path d="M496,676 q10,-2 18,4 M494,688 q10,0 18,4" fill="none" stroke="{OUT}" stroke-width="3"/>
<path d="M296,708 C276,712 268,730 280,742 C292,752 312,746 314,732 Z" fill="{SKIN}" stroke="{OUT}" stroke-width="5"/>
"""


def eye(cx, cy, p, side):
    if p.blink > 0.85:
        return (f'<path d="M{cx - 36},{cy + 4} Q{cx},{cy + 22} {cx + 36},{cy + 4}" fill="none" stroke="{OUT}" '
                f'stroke-width="7" stroke-linecap="round"/>')
    ry = 44 * (1 - p.blink)
    ix, iy = cx + p.look_x * 8, cy + 4 + p.look_y * 6
    cid = f"eye{side}"
    return f"""
<defs><clipPath id="{cid}"><ellipse cx="{cx}" cy="{cy}" rx="37" ry="{ry:.1f}"/></clipPath></defs>
<ellipse cx="{cx}" cy="{cy}" rx="37" ry="{ry:.1f}" fill="#FFFFFF"/>
<g clip-path="url(#{cid})">
 <ellipse cx="{cx}" cy="{cy - ry + 6:.1f}" rx="40" ry="14" fill="#E8D8D0"/>
 <circle cx="{ix:.1f}" cy="{iy:.1f}" r="29" fill="url(#iris)"/>
 <circle cx="{ix:.1f}" cy="{iy:.1f}" r="14" fill="#1E0E08"/>
 <circle cx="{ix - 10:.1f}" cy="{iy - 12:.1f}" r="9" fill="#FFFFFF"/>
 <circle cx="{ix + 11:.1f}" cy="{iy + 11:.1f}" r="4" fill="#FFFFFF" opacity="0.9"/>
</g>
<ellipse cx="{cx}" cy="{cy}" rx="37" ry="{ry:.1f}" fill="none" stroke="{OUT}" stroke-width="3"/>
<path d="M{cx - 42},{cy - ry * 0.55:.1f} Q{cx},{cy - ry - 12:.1f} {cx + 42},{cy - ry * 0.45:.1f}"
  fill="none" stroke="#2A1610" stroke-width="9" stroke-linecap="round"/>
<path d="M{cx + side * 38},{cy - ry * 0.5:.1f} l{side * 10},-8" stroke="#2A1610" stroke-width="6" stroke-linecap="round"/>
"""


def head(p):
    bu = p.brow * 10
    sm = p.smile
    mo = p.talk
    # mouth: lopsided confident smile, opens when talking
    if mo < 0.08:
        mouth = (f'<path d="M362,{452 - sm * 8:.1f} Q402,{468 + sm * 16:.1f} 446,{446 - sm * 10:.1f}" fill="none" '
                 f'stroke="{OUT}" stroke-width="6" stroke-linecap="round"/>'
                 f'<path d="M446,{446 - sm * 10:.1f} q6,-4 8,-10" fill="none" stroke="{OUT}" stroke-width="5" '
                 f'stroke-linecap="round"/>')
    else:
        h = 8 + mo * 26
        mouth = (f'<path d="M364,{450 - sm * 6:.1f} Q404,{458 + sm * 6:.1f} 444,{446 - sm * 8:.1f} '
                 f'Q440,{456 + h:.1f} 404,{460 + h:.1f} Q370,{456 + h:.1f} 364,{450 - sm * 6:.1f} Z" fill="#7A2A2A" '
                 f'stroke="{OUT}" stroke-width="5" stroke-linejoin="round"/>'
                 f'<path d="M376,{454:.1f} Q404,{458:.1f} 432,{451:.1f} L430,{458:.1f} Q404,{463:.1f} 378,{460:.1f} Z" '
                 f'fill="#FFFFFF"/>'
                 f'<ellipse cx="404" cy="{452 + h:.1f}" rx="{16 + mo * 6:.1f}" ry="{4 + mo * 5:.1f}" fill="#E07070"/>')
    face = ("M400,172 C505,172 556,245 556,332 C556,425 505,505 400,508 "
            "C295,505 244,425 244,332 C244,245 295,172 400,172 Z")
    return f"""
<path d="M236,330 C210,200 300,120 410,124 C530,128 600,210 566,340 C560,260 520,220 400,214 C290,220 246,260 236,330 Z"
  fill="{HAIR_SH}" stroke="{OUT}" stroke-width="6"/>
<ellipse cx="246" cy="360" rx="26" ry="38" fill="{SKIN}" stroke="{OUT}" stroke-width="6"/>
<ellipse cx="554" cy="360" rx="26" ry="38" fill="{SKIN_SH}" stroke="{OUT}" stroke-width="6"/>
<path d="M248,362 q8,-12 12,0 M552,362 q-8,-12 -12,0" fill="none" stroke="{OUT}" stroke-width="3"/>
<defs><clipPath id="face"><path d="{face}"/></clipPath></defs>
<path d="{face}" fill="url(#skin)"/>
<g clip-path="url(#face)">
  <path d="M498,180 C470,300 486,420 452,520 L600,520 L600,180 Z" fill="{SKIN_SH}" opacity="0.45"/>
  <ellipse cx="400" cy="230" rx="170" ry="60" fill="{SKIN_SH}" opacity="0.35"/>
</g>
<path d="{face}" fill="none" stroke="{OUT}" stroke-width="6"/>
<ellipse cx="312" cy="420" rx="44" ry="26" fill="url(#blush)"/>
<ellipse cx="492" cy="420" rx="44" ry="26" fill="url(#blush)"/>
<g fill="#C27A55" opacity="0.8">
 <circle cx="296" cy="408" r="3"/><circle cx="312" cy="400" r="2.6"/><circle cx="322" cy="414" r="2.4"/>
 <circle cx="478" cy="410" r="3"/><circle cx="494" cy="400" r="2.6"/><circle cx="504" cy="414" r="2.4"/>
</g>
{eye(338, 352, p, -1)}
{eye(468, 352, p, 1)}
<path d="M292,{292 - bu:.1f} Q330,{268 - bu:.1f} 374,{286 - bu:.1f} L370,{298 - bu:.1f} Q332,{284 - bu:.1f} 296,{304 - bu:.1f} Z"
  fill="#5A2810" stroke="{OUT}" stroke-width="3" stroke-linejoin="round"/>
<path d="M430,{284 - bu * 1.2:.1f} Q474,{264 - bu * 1.2:.1f} 512,{286 - bu * 1.2:.1f} L508,{298 - bu * 1.2:.1f} Q474,{280 - bu * 1.2:.1f} 434,{296 - bu * 1.2:.1f} Z"
  fill="#5A2810" stroke="{OUT}" stroke-width="3" stroke-linejoin="round"/>
<path d="M402,392 Q414,414 398,420" fill="none" stroke="{SKIN_SH}" stroke-width="6" stroke-linecap="round"/>
<ellipse cx="392" cy="402" rx="5" ry="3" fill="#FFFFFF" opacity="0.6"/>
{mouth}
<path d="M246,320 C232,250 262,170 330,150 C318,170 316,190 322,200 C340,160 380,128 440,132
  C426,148 422,164 428,176 C462,150 520,150 552,178 C534,184 524,196 524,210 C548,206 568,226 566,262
  C550,244 532,242 520,250 C530,270 534,296 530,316 C518,286 498,262 470,252 C476,272 472,290 462,302
  C452,272 432,252 404,244 C402,264 392,280 378,290 C376,268 366,250 350,240 C340,262 322,276 300,282
  C304,262 300,246 292,238 C270,262 256,292 246,320 Z" fill="{HAIR}" stroke="{OUT}" stroke-width="6" stroke-linejoin="round"/>
<path d="M300,190 C330,168 372,156 410,160 M450,170 C480,166 510,172 530,190" fill="none" stroke="{HAIR_HI}"
  stroke-width="10" stroke-linecap="round" opacity="0.9"/>
<path d="M350,236 C362,214 380,200 404,196 M470,246 C478,228 494,216 514,214" fill="none" stroke="{HAIR_SH}"
  stroke-width="6" stroke-linecap="round"/>
<path d="M380,128 C370,100 390,80 420,76 C410,92 410,104 418,114 Z" fill="{HAIR}" stroke="{OUT}" stroke-width="6" stroke-linejoin="round"/>
"""


def svg(p: Pose2):
    b = p.breath
    body = '<g transform="translate(400 860) scale(1.14 0.8) translate(-400 -860)">' + legs() + "</g>" + f'<g transform="translate(0 {-b * 4:.2f})">' + torso(b) + arms() + "</g>"
    hd = (f'<g transform="translate(0 {-b * 6:.2f}) rotate({p.tilt:.2f} 400 500)">' + head(p) + "</g>")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="150 40 500 1210" width="500" height="1210">'
            f'{defs()}<g transform="rotate({p.sway:.2f} 400 1230)">{body}{hd}</g></svg>')


def render(p, height):
    png = cairosvg.svg2png(bytestring=svg(p).encode(), output_height=int(height),
                           output_width=int(height * 500 / 1210))
    return Image.open(io.BytesIO(png)).convert("RGBA")


if __name__ == "__main__":
    import sys
    im = render(Pose2(), 1000)
    bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
    bg.alpha_composite(im)
    bg.convert("RGB").save(sys.argv[1] if len(sys.argv) > 1 else "/tmp/cartoon_v2.png")
