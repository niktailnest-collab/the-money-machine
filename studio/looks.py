"""The look of a film: its own place, materials and one strong colour, chosen for its story. The narrator, the typeface, the way sources
are shown, the editing and the light rules stay the same in every film (owner, 25 Dec 2026: recognisable, but never all alike).

A look is used by the AI scenes (room, elsewhere: words) and by the 3D desk (wood, wall, accent, mug, plant: numbers), so both show the
same place. "plate" is the empty room, painted once per film, that stands out of focus behind the desk.
"""
LOOKS = {
    "oak": dict(
        fits="a quiet solo story; someone alone with an idea; the default", accent_name="orange",
        room="The room: small modern apartment, pale oak desk directly under one big window on the left, white wall, two green potted plants on the sill, one matte black mug, one plain silver laptop with no logo.",
        elsewhere="Present-day interior with a large window on the left, pale wood, a few green plants, plain walls, calm and uncluttered."),
    "walnut": dict(
        fits="old industries, law, finance, inheritance, a second career, big sums, deals", accent_name="brass yellow",
        room="The room: old city office with dark walnut desk directly under one tall window on the left, deep green wall, a shelf of plain dark books out of focus, one white cup, one plain silver laptop with no logo.",
        elsewhere="Present-day interior with one tall window on the left, dark walnut wood, deep green walls, brass details, calm and uncluttered.",
        wood=(.475, 1.25, .20), wall=(.055, .10, .075), accent=(.92, .50, .045), mug=(.80, .79, .75), plant=False),
    "workshop": dict(
        fits="people who build, repair, sell or ship real things; hardware; trades; food; hands", accent_name="signal red",
        room="The room: small bright workshop, scratched birch plywood workbench directly under one wide window on the left, bare brick wall painted light grey, a few plain tools on hooks out of focus, one steel cup, one plain dark laptop with no logo.",
        elsewhere="Present-day small workshop or shop interior with a wide window on the left, birch plywood, grey painted brick, plain tools, uncluttered.",
        wood=(.505, .62, 1.12), wall=(.46, .47, .48), accent=(.80, .022, .016), mug=(.42, .43, .45), plant=False),
    "night": dict(
        fits="games, music, crypto, security, hackers, night work, risk and speed", accent_name="electric yellow-green",
        room="The room: small top-floor studio, black stained wood desk directly under one large window on the left, dark blue-grey wall, city lights far away outside, one dark ceramic mug, one plain black laptop with no logo.",
        elsewhere="Present-day interior with a large window on the left, black wood, dark blue-grey walls, few objects, uncluttered.",
        wood=(.52, .3, .06), wall=(.045, .055, .075), accent=(.56, .82, .03), mug=(.10, .11, .13), plant=False),
    "coast": dict(
        fits="travel, creators, families, health, a change of life, moving away", accent_name="coral",
        room="The room: airy white-painted wooden house, white painted desk directly under one big window on the left, pale blue-grey wall, a glass with dried grasses on the sill, one pale ceramic mug, one plain silver laptop with no logo.",
        elsewhere="Present-day bright interior with a large window on the left, white painted wood, pale blue-grey walls, calm and uncluttered.",
        wood=(.50, .16, 1.75), wall=(.50, .58, .62), accent=(1., .105, .06), mug=(.72, .76, .78), plant=False),
    "clay": dict(
        fits="people from warm countries, teachers, communities, language, culture, small local businesses", accent_name="cobalt blue",
        room="The room: sunlit flat with warm terracotta plaster wall, light ash wood desk directly under one big window on the left, one large green plant on the floor out of focus, one handmade clay cup, one plain silver laptop with no logo.",
        elsewhere="Present-day interior with a large window on the left, terracotta plaster walls, light ash wood, a green plant, uncluttered.",
        wood=(.49, .80, 1.18), wall=(.44, .19, .11), accent=(.012, .065, .62), mug=(.36, .15, .09), plant=True),
}
OLD = "oak"


def of(doc):
    return doc.get("look") if doc.get("look") in LOOKS else OLD


def get(doc):
    return LOOKS[of(doc)]


def numbers(doc):
    """What the 3D desk needs. None for the first look, so that pictures already made keep their names."""
    name = of(doc)
    return None if name == OLD else dict({k: LOOKS[name][k] for k in ("wood", "wall", "accent", "mug", "plant")}, name=name)


def recent(root, n=2, skip=""):
    """The looks of the newest documentaries, newest first."""
    import glob
    import json
    import os
    out = []
    for p in glob.glob(os.path.join(root, "episodes", "*", "doc.json")):
        try:
            d = json.load(open(p, encoding="utf-8"))
        except ValueError:
            continue
        if d.get("slug") != skip and not str(d.get("slug", "")).startswith("exam-"):
            out.append((d.get("written") or "", of(d)))
    return [x for _, x in sorted(out, reverse=True)[:n]]


def choice(root, skip=""):
    """The looks a new film may have, as text for the writer: never one of the last two."""
    used = recent(root, 2, skip)
    return {k: v["fits"] for k, v in LOOKS.items() if k not in used}
