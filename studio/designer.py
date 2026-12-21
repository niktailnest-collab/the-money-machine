"""Designs the cartoon characters (style "cartoon"): turns each character's written look into a drawing spec for
engine/puppet.py, and makes sure no two people in a film look alike (owner, 18 Dec 2026: "the friend looks exactly
like the main character, I can't tell who is talking").

Real people's designs are kept in data/design_bank.json under their full name, so a real person who comes back in a
later film looks the same (21 Dec 2026: it was kept at the repo root, which no workflow saved, and under the short id
"ben", which a different Ben would have inherited). Fictional people never take a saved design.
    python studio/designer.py <slug>        # fills chars[id]["design"] in the storyboard
"""
import json
import os
import re
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BANK = os.path.join(ROOT, "data", "design_bank.json")

SKINS = {"pale": [0.99, 0.89, 0.79], "fair": [0.98, 0.86, 0.74], "light": [0.95, 0.80, 0.66],
         "olive": [0.87, 0.69, 0.52], "tan": [0.80, 0.60, 0.43], "brown": [0.66, 0.46, 0.32],
         "dark": [0.48, 0.33, 0.23]}
SKIN_WORDS = [(r"\b(pale|very fair)\b", "pale"), (r"\bfair\b", "fair"), (r"\b(olive|mediterranean|latin|hispanic|"
              r"middle eastern|arab|persian|turkish)\b", "olive"), (r"\b(tan|tanned|south ?east asian|filipin|"
              r"indonesian|malay|thai)\b", "tan"), (r"\b(indian|pakistani|bangladeshi|sri lankan|brown)\b", "brown"),
              (r"\b(black|african|dark[- ]skinned|nigerian|ghanaian|kenyan)\b", "dark"),
              (r"\b(vietnamese|chinese|japanese|korean|east asian|singapore|taiwan)\b", "light"),
              (r"\b(white|caucasian|european|american|british|german|french|swedish|russian)\b", "fair")]
HAIR_COLOURS = {"black": [0.08, 0.07, 0.08], "dark brown": [0.22, 0.13, 0.08], "brown": [0.38, 0.22, 0.12],
                "auburn": [0.50, 0.20, 0.10], "red": [0.70, 0.28, 0.12], "blonde": [0.86, 0.70, 0.40],
                "grey": [0.62, 0.62, 0.64], "white": [0.90, 0.90, 0.90]}
HAIRS = ["short", "side", "messy", "curly", "buzz", "long", "ponytail", "bun"]
TOPS = ["tshirt", "hoodie", "shirt", "blazer"]
# clothes colours that read well on painted sets and differ clearly from each other
COLOURS = [[0.20, 0.45, 0.85], [0.88, 0.47, 0.20], [0.25, 0.62, 0.42], [0.62, 0.30, 0.65], [0.90, 0.75, 0.25],
           [0.85, 0.30, 0.35], [0.93, 0.93, 0.90], [0.22, 0.25, 0.32], [0.30, 0.65, 0.75]]
PANTS = [[0.22, 0.25, 0.35], [0.30, 0.35, 0.25], [0.35, 0.28, 0.22], [0.18, 0.18, 0.20], [0.55, 0.50, 0.42]]


def _h(*xs):
    return zlib.crc32("|".join(map(str, xs)).encode())


def from_look(cid, look):
    """A first design read from the written look; the rest is chosen from the character's id (stable)."""
    t = " " + (look or "").lower() + " "
    fem = bool(re.search(r"\b(woman|female|girl|she|her|lady|mother|wife|sister|daughter)\b", t))
    d = {"feminine": fem}
    skin = next((k for pat, k in SKIN_WORDS if re.search(pat, t)), None)
    d["skin"] = SKINS[skin or list(SKINS)[1 + _h(cid, "skin") % 5]]
    d["_skin_free"] = skin is None  # (no skin tone in the description: free to differ from the others)
    if re.search(r"\b(grey|gray|silver)[- ]?hair|\b(50s|60s|70s|older|elderly|senior)\b", t):
        hc = "grey"
    else:
        hc = next((k for k in ("dark brown", "auburn", "blonde", "red", "brown", "black", "white")
                   if re.search(rf"\b{k}\b", t)), None)
    d["hair_color"] = HAIR_COLOURS[hc or ("black" if skin in ("light", "brown", "dark", "tan") else
                                          list(HAIR_COLOURS)[_h(cid, "hc") % 4])]
    hair = None
    for k, pat in (("curly", r"curl|afro|wavy"), ("buzz", r"buzz|shaved|bald|crew ?cut"), ("ponytail", r"ponytail"),
                   ("bun", r"\bbun\b"), ("long", r"long hair|shoulder"), ("messy", r"messy|tousled|unkempt"),
                   ("side", r"side[- ]part|neat|slicked|combed")):
        if re.search(pat, t):
            hair = k
            break
    d["hair"] = hair or (["long", "ponytail", "bun"] if fem else ["short", "side", "messy"])[_h(cid, "hair") % 3]
    top = None
    for k, pat in (("tshirt", r"t-shirt|tee\b|tshirt"), ("hoodie", r"hoodie|sweatshirt"),
                   ("blazer", r"blazer|suit\b|jacket|formal"), ("shirt", r"shirt|button"),
                   ("hoodie" if _h(cid, "casual") % 2 else "tshirt", r"casual")):
        if re.search(pat, t):
            top = k
            break
    d["top"] = top or TOPS[_h(cid, "top") % 4]
    d["top_color"] = COLOURS[_h(cid, "col") % len(COLOURS)]
    d["pants"] = PANTS[_h(cid, "pants") % len(PANTS)]
    d["glasses"] = bool(re.search(r"glasses|spectacles", t))
    d["beard"] = not fem and bool(re.search(r"beard|stubble|goatee", t))
    d["width"] = 1.15 if re.search(r"\b(broad|stocky|heavy|big|large)\b", t) else 0.9 if fem else 1.0
    return d


def sig(d):
    return (d["hair"], d["top"], tuple(round(x, 1) for x in d["top_color"]), tuple(round(x, 1) for x in d["hair_color"]))


def distinct(designs):
    """Change later characters until each differs from every earlier one in hair style, clothes and colour."""
    out = {}
    for cid, d in designs.items():
        d = dict(d)
        for k in range(12):
            clash = [o for o in out.values() if o["hair"] == d["hair"] or o["top"] == d["top"] or
                     o["top_color"] == d["top_color"]]
            if d.get("_skin_free") and any(o["skin"] == d["skin"] for o in out.values()):
                pool = [v for v in SKINS.values() if v not in [o["skin"] for o in out.values()]]
                d["skin"] = pool[_h(cid) % len(pool)] if pool else d["skin"]
            if not clash:
                break
            if any(o["hair"] == d["hair"] for o in clash):
                pool = [h for h in (HAIRS[3:] if d["feminine"] else HAIRS[:5]) if h not in {o["hair"] for o in out.values()}]
                d["hair"] = pool[k % len(pool)] if pool else d["hair"]
            if any(o["top"] == d["top"] for o in clash):
                pool = [x for x in TOPS if x not in {o["top"] for o in out.values()}]
                d["top"] = pool[k % len(pool)] if pool else d["top"]
            if any(o["top_color"] == d["top_color"] for o in clash):
                used = [o["top_color"] for o in out.values()]
                pool = [c for c in COLOURS if c not in used]
                d["top_color"] = pool[k % len(pool)] if pool else d["top_color"]
        d.pop("_skin_free", None)
        out[cid] = d
    return out


def _key(c):
    """A real person's saved-design key: the full name, lowercased ("ben cera"); none without a name."""
    return " ".join(str(c.get("name") or "").lower().split())


def design_cast(sb):
    """Fill chars[id]["design"] for every character (people in design_bank.json keep their design)."""
    bank = json.load(open(BANK)) if os.path.exists(BANK) else {}
    fresh, fixed = {}, {}
    for cid, c in sb["chars"].items():
        if cid == "narr":
            continue
        look = from_look(cid, c.get("desc") or (c.get("cast") or {}).get("face_prompt", ""))
        saved = bank.get(_key(c)) if not c.get("fictional", True) and _key(c) else None
        own = c.get("design") if isinstance(c.get("design"), dict) and c.get("design") else saved
        if isinstance(own, dict) and own:  # (a hand-written design may give only some fields: the rest from the look)
            fixed[cid] = {**{k: v for k, v in look.items() if k != "_skin_free"}, **own}
        else:
            fresh[cid] = look
    allx = distinct({**fixed, **fresh})
    for cid, d in allx.items():
        sb["chars"][cid]["design"] = fixed.get(cid, d)
        if not sb["chars"][cid].get("fictional", True):  # real people keep their look in later films
            if _key(sb["chars"][cid]):
                bank[_key(sb["chars"][cid])] = sb["chars"][cid]["design"]
    json.dump(bank, open(BANK, "w"), indent=1, ensure_ascii=False)
    return sb


if __name__ == "__main__":
    p = os.path.join(ROOT, "episodes", sys.argv[1], "storyboard.json")
    sb = design_cast(json.load(open(p, encoding="utf-8")))
    json.dump(sb, open(p, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    for cid, c in sb["chars"].items():
        if c.get("design"):
            print(cid, {k: c["design"][k] for k in ("hair", "top", "glasses", "beard")})
