"""Character style options for the motion-graphics look (same Maya, three levels of finish),
plus an expression row for the recommended one. Output: one comparison image.

python char_styles.py <out.png>
"""
import io
import sys

import cairosvg
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from mg_sample import C, DEFS, maya  # noqa: E402

SK, SK_D, SK_L = "#EDB08A", "#D38C66", "#F7CBAA"
HA, HA_L = "#2A1C22", "#5A3A44"
SW, SW_D, SW_L = "#2BB3A3", "#1D857A", "#5FD3C4"
IRIS = "#6B3E26"

GRAD = """<defs>
<radialGradient id="skinG" cx="0.4" cy="0.35" r="0.75"><stop offset="0" stop-color="#F9D2B3"/><stop offset="0.6" stop-color="#EDB08A"/><stop offset="1" stop-color="#C98058"/></radialGradient>
<radialGradient id="hairG" cx="0.35" cy="0.25" r="0.8"><stop offset="0" stop-color="#5A3A44"/><stop offset="0.5" stop-color="#2E1E25"/><stop offset="1" stop-color="#160E12"/></radialGradient>
<linearGradient id="swG" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#5FD3C4"/><stop offset="0.5" stop-color="#2BB3A3"/><stop offset="1" stop-color="#16675F"/></linearGradient>
<radialGradient id="irisG" cx="0.5" cy="0.6" r="0.6"><stop offset="0" stop-color="#C08048"/><stop offset="0.6" stop-color="#6B3E26"/><stop offset="1" stop-color="#2E180E"/></radialGradient>
<radialGradient id="blushG"><stop offset="0" stop-color="#F2705C" stop-opacity="0.45"/><stop offset="1" stop-color="#F2705C" stop-opacity="0"/></radialGradient>
<clipPath id="faceClip"><path d="M-92,-40 Q-96,-120 0,-128 Q96,-120 92,-40 Q92,40 58,86 Q30,118 0,120 Q-30,118 -58,86 Q-92,40 -92,-40 Z"/></clipPath>
</defs>"""

FACE = "M-92,-40 Q-96,-120 0,-128 Q96,-120 92,-40 Q92,40 58,86 Q30,118 0,120 Q-30,118 -58,86 Q-92,40 -92,-40 Z"


def eye(x, mood, soft):
    """Almond eye with iris, pupil, two highlights, lid line and a lash flick."""
    sx = 1 if x > 0 else -1
    if mood == "laugh":
        return (f'<path d="M{x - 26},8 Q{x},-16 {x + 26},8" stroke="{HA}" stroke-width="7" fill="none" '
                f'stroke-linecap="round"/>')
    h = 30 if mood == "wow" else 25
    iris = "url(#irisG)" if soft else IRIS
    lid = -h - (6 if mood == "wow" else 0)
    look = 4 if mood == "think" else 0
    cid = f"ec{x}{mood}"
    return (f'<defs><clipPath id="{cid}"><path d="M{x - 30},2 Q{x},{lid} {x + 30},2 Q{x},{h} {x - 30},2 Z"/></clipPath></defs>'
            f'<path d="M{x - 30},2 Q{x},{lid} {x + 30},2 Q{x},{h} {x - 30},2 Z" fill="#FFFFFF"/>'
            f'<g clip-path="url({chr(35)}{cid})">'
            f'<circle cx="{x + look}" cy="{3 - look}" r="17" fill="{iris}"/>'
            f'<circle cx="{x + look}" cy="{3 - look}" r="8.5" fill="#140A06"/>'
            f'<circle cx="{x + look - 6}" cy="{-4 - look}" r="5" fill="#FFFFFF"/>'
            f'<circle cx="{x + look + 6}" cy="{9 - look}" r="2.2" fill="#FFFFFF" opacity="0.8"/></g>'
            f'<path d="M{x - 32},3 Q{x},{lid - 4} {x + 32},2" stroke="{HA}" stroke-width="6" fill="none" '
            f'stroke-linecap="round"/>'
            f'<path d="M{x + sx * 31},{1} q{sx * 6},-3 {sx * 11},-10" stroke="{HA}" stroke-width="4.5" fill="none" stroke-linecap="round"/>')


def brows(mood):
    lift = {"wow": -14, "think": 0, "laugh": -6, "happy": -2}.get(mood, 0)
    tilt_r = -8 if mood == "think" else 0
    return (f'<path d="M-62,{-40 + lift} Q-38,{-54 + lift} -14,{-44 + lift}" stroke="{HA}" stroke-width="9" '
            f'fill="none" stroke-linecap="round"/>'
            f'<path d="M14,{-44 + lift + tilt_r} Q38,{-54 + lift + tilt_r} 62,{-40 + lift}" stroke="{HA}" '
            f'stroke-width="9" fill="none" stroke-linecap="round"/>')


def mouth(mood):
    if mood == "wow":
        return '<ellipse cx="0" cy="72" rx="13" ry="17" fill="#5B2230"/><ellipse cx="0" cy="80" rx="8" ry="6" fill="#E0757A"/>'
    if mood == "laugh":
        return ('<path d="M-30,60 Q0,104 30,60 Z" fill="#5B2230"/>'
                '<path d="M-24,62 Q0,70 24,62 L22,68 Q0,74 -22,68 Z" fill="#FFFFFF"/>'
                '<path d="M-14,84 Q0,94 14,84 Q0,80 -14,84 Z" fill="#E0757A"/>')
    if mood == "think":
        return f'<path d="M-16,72 Q2,66 20,70" stroke="#A4524A" stroke-width="6" fill="none" stroke-linecap="round"/>'
    return ('<path d="M-24,64 Q0,84 24,64 Q0,74 -24,64 Z" fill="#C8605A"/>'
            '<path d="M-24,64 Q0,90 24,64" stroke="#A4524A" stroke-width="4" fill="none" stroke-linecap="round"/>'
            '<ellipse cx="6" cy="74" rx="6" ry="2.5" fill="#FFFFFF" opacity="0.5"/>')


def maya_v2(mood="happy", soft=False, tilt=0):
    """Detailed flat-vector Maya (soft=True adds gradients, rim light and depth: the '2.5D' look)."""
    skin = "url(#skinG)" if soft else SK
    hair = "url(#hairG)" if soft else HA
    sweater = "url(#swG)" if soft else SW
    rim = (f'<path d="{FACE}" fill="none" stroke="#FFE3C9" stroke-width="5" opacity="0.7" '
           f'transform="translate(-3,-2)" clip-path="url(#faceClip)"/>') if soft else ""
    hair_shine = (f'<path d="M-70,-110 Q-20,-150 40,-128" stroke="#8A6672" stroke-width="10" fill="none" '
                  f'stroke-linecap="round" opacity="0.8"/>') if soft else (
        f'<path d="M-70,-110 Q-20,-150 40,-128" stroke="{HA_L}" stroke-width="8" fill="none" stroke-linecap="round"/>')
    body = (
        # torso + shoulders
        f'<path d="M-190,330 Q-200,170 -120,140 Q-60,118 0,120 Q60,118 120,140 Q200,170 190,330 Z" fill="{sweater}"/>'
        f'<path d="M70,135 Q170,165 190,330 L110,330 Q120,210 70,135 Z" fill="{SW_D}" opacity="{0.35 if soft else 0.55}"/>'
        f'<path d="M-120,200 Q-110,260 -118,330" stroke="{SW_D}" stroke-width="5" fill="none" opacity="0.5"/>'
        f'<path d="M80,210 Q92,260 86,330" stroke="{SW_D}" stroke-width="5" fill="none" opacity="0.5"/>'
        # collar + necklace
        f'<path d="M-62,128 Q0,180 62,128 Q0,150 -62,128 Z" fill="{SW_D}"/>'
        f'<path d="M-40,140 Q0,176 40,140" stroke="{C["gold"]}" stroke-width="3" fill="none"/>'
        f'<circle cx="0" cy="168" r="7" fill="{C["gold"]}"/>'
        # neck
        f'<path d="M-34,70 L-34,140 Q0,160 34,140 L34,70 Z" fill="{SK_D}"/>'
    )
    head = (
        f'<g transform="rotate({tilt})">'
        f'<circle cx="18" cy="-168" r="58" fill="{hair}"/>'                                        # bun
        f'<path d="M-25,-205 Q18,-232 60,-200" stroke="{C["coral"]}" stroke-width="12" fill="none" stroke-linecap="round"/>'
        f'<path d="M-112,-30 Q-124,-150 0,-152 Q124,-150 112,-30 Q118,30 96,56 Q80,20 70,0 L-70,0 Q-80,20 -96,56 Q-118,30 -112,-30 Z" fill="{hair}"/>'   # back hair
        f'<ellipse cx="-92" cy="10" rx="18" ry="26" fill="{SK_D}"/><ellipse cx="92" cy="10" rx="18" ry="26" fill="{SK_D}"/>'
        f'<circle cx="-92" cy="34" r="5" fill="{C["gold"]}"/><circle cx="92" cy="34" r="5" fill="{C["gold"]}"/>'
        f'<path d="{FACE}" fill="{skin}"/>'
        f'<g clip-path="url(#faceClip)">'
        f'<path d="M40,-130 Q100,-20 60,130 L120,130 L120,-130 Z" fill="{SK_D}" opacity="{0.25 if soft else 0.45}"/>'
        f'<ellipse cx="0" cy="-100" rx="110" ry="40" fill="{SK_D}" opacity="0.35"/></g>'
        f'{rim}'
        f'<ellipse cx="-56" cy="40" rx="26" ry="16" fill="url(#blushG)"/><ellipse cx="56" cy="40" rx="26" ry="16" fill="url(#blushG)"/>'
        f'{eye(-38, mood, soft)}{eye(38, mood, soft)}{brows(mood)}'
        f'<path d="M-4,10 Q-12,36 -2,42 Q8,46 14,40" stroke="{SK_D}" stroke-width="5" fill="none" stroke-linecap="round"/>'
        f'{mouth(mood)}'
        # fringe: side-swept bangs in separate locks
        f'<path d="M-96,-40 Q-100,-140 10,-140 Q90,-138 100,-50 Q70,-100 20,-104 Q40,-80 30,-56 Q10,-96 -30,-100 '
        f'Q-50,-70 -96,-40 Z" fill="{hair}"/>'
        f'{hair_shine}'
        f'<path d="M-40,-128 Q-10,-120 20,-104" stroke="{HA_L}" stroke-width="4" fill="none" opacity="0.7"/>'
        f'</g>')
    return f'{body}<g transform="translate(0,-22)">{head}</g>'


def panel(svg_inner, w=640, h=720, bg="#FBF4E8"):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{DEFS}{GRAD}'
           f'<rect width="{w}" height="{h}" fill="{bg}"/>'
           f'<circle cx="{w * 0.78}" cy="{h * 0.22}" r="150" fill="{C["teal"]}" opacity="0.10"/>'
           f'<circle cx="{w * 0.2}" cy="{h * 0.8}" r="120" fill="{C["gold"]}" opacity="0.12"/>'
           f'{svg_inner}</svg>')
    return Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode()))).convert("RGB")


def main(out):
    font = ImageFont.truetype("/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf", 34)
    small = ImageFont.truetype("/usr/share/fonts/truetype/google-fonts/Poppins-Medium.ttf", 24)
    a = panel(f'<g transform="translate(320,700) scale(1.25)">{maya(0, 0, 1.0, 0.5, "happy", "desk", 0.0)}</g>')
    b = panel(f'<g transform="translate(320,420) scale(1.12)">{maya_v2("happy", False, -3)}</g>')
    c = panel(f'<g transform="translate(320,420) scale(1.12)">{maya_v2("happy", True, -3)}</g>')
    row2 = [panel(f'<g transform="translate(320,420) scale(1.12)">{maya_v2(m, True, t)}</g>', bg=bgc)
            for m, t, bgc in (("wow", 4, "#EAF6F4"), ("think", -6, "#F3EFFC"), ("laugh", -2, "#FDF0E6"))]
    sheet = Image.new("RGB", (1920 + 80, 2 * 720 + 240), "#FFFFFF")
    d = ImageDraw.Draw(sheet)
    labels = [("A  Current", "simple, Kurzgesagt-like"), ("B  Detailed flat", "real eyes, hair locks, shading"),
              ("C  Soft 2.5D", "B + gradients, rim light, depth")]
    for i, (im, (t1, t2)) in enumerate(zip((a, b, c), labels)):
        sheet.paste(im, (20 + i * 660, 110))
        d.text((20 + i * 660, 20), t1, font=font, fill="#141A33")
        d.text((20 + i * 660, 62), t2, font=small, fill="#6B7290")
    d.text((20, 850), "Style C acting: surprised / thinking / laughing", font=font, fill="#141A33")
    for i, im in enumerate(row2):
        sheet.paste(im, (20 + i * 660, 910))
    sheet.save(out, quality=92)
    print("saved", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/tmp/char_styles.png")
