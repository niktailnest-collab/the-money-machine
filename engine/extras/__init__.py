"""The studio's workshop: features it builds for itself (owner, 20 Dec 2026: "it should have no limits... we never
know the future and what new things might come... it should be free").

When the strategist learns something the engine can't do yet, studio/builder.py writes a NEW file here - never
edits the core engine - and it is only kept after the tests pass and a vision AI agrees the rendered result shows
the idea and looks right. Each file declares what it adds; the loader below plugs it in. A file that fails to load
is skipped, so a bad feature can never stop a film. Feature files import engine modules inside their functions
(not at the top), and use only the standard library, math, numpy and cairo.

A feature file sets one of:
    KIND = "receipt"     + def draw(ctx, show, u)       a new explainer graphic (1600x900 box, like engine/shows.py)
    POSE = "cheer"       + HANDS = {...}                a new gesture (hand targets like engine/puppet.POSES)
    EFFECT = "glitch"    + def draw(ctx, t, u, fw, fh)  a full-frame effect drawn over a line (u: 0..1 through it)
                           (optional keyword label="": short words the scene gives it, e.g. a freeze-frame's
                           caption; optional HOLD = 0.2: the picture freezes from that point of the line)
    SOUND = "riser"      + def make(sr, rng)            a new sound effect (returns a float numpy array)
    PROP = "coffee"      + def draw(ctx, x, y, scale, t)  an object held in a character's hand or standing on
                           their desk: centred on (x, y), about 100*scale tall, upright (never mirrored)
    TRANSITION = "iris"  + def draw(ctx, u, fw, fh)     how a scene begins: drawn over the cut between two scenes,
                           u 0..1 through it; it covers the picture fully at u = 0.5 (the cut) and is gone at
                           u = 0 and u = 1 (optional DURATION = seconds, 0.3-1.5, default 0.8)
and always:
    DESCRIBE = "one line: what it is and when to use it"  (shown to the writers so they can use it)
    SFX = "whoosh"       (optional: the sound when a graphic, effect, prop or transition appears)

kit.py is the workshop's toolbox (not a feature): easing, text that fits, stars, sparkles, coins, banknotes, a
phone, arrows, items from a show, and a snapshot of the frame for effects that move the picture (zoom, shake).
"""
import importlib
import os
import pkgutil

_cache = None
# group: (the name attribute, what it must have, the feature type in words, where the writers put it)
GROUPS = {
    "graphics": ("KIND", "draw", "graphic", 'a "shows" kind for the line'),
    "poses": ("POSE", "HANDS", "gesture", 'a gesture in "acts"'),
    "effects": ("EFFECT", "draw", "effect", '"effects": {line_id: name} or {line_id: {"name", "label"}}'),
    "sounds": ("SOUND", "make", "sound", "played by the features above, nothing to place"),
    "props": ("PROP", "draw", "prop", '"props": {line_id: name}: held from that line on (or on their desk)'),
    "transitions": ("TRANSITION", "draw", "transition", '"transition": name, how the scene begins'),
}
TYPES = {g: v[2] for g, v in GROUPS.items()}  # "graphics" -> "graphic"
GROUP_OF = {v[2]: g for g, v in GROUPS.items()}  # "graphic" -> "graphics"


def load():
    """{"graphics": {name: module}, "poses": {...}, "effects": {...}, "sounds": {...}, "props": {...},
    "transitions": {...}}"""
    global _cache
    if _cache is not None:
        return _cache
    out = {g: {} for g in GROUPS}
    _cache = out  # (set first: a feature file importing the engine never loads the workshop twice)
    for m in pkgutil.iter_modules([os.path.dirname(__file__)]):
        try:
            mod = importlib.import_module(f"engine.extras.{m.name}")
        except Exception as e:  # (a broken feature is left out, never a broken film)
            print(f"[extras] {m.name} skipped: {type(e).__name__} {e}", flush=True)
            continue
        if not isinstance(getattr(mod, "DESCRIBE", None), str):
            continue
        for group, (attr, need, _t, _w) in GROUPS.items():
            name = getattr(mod, attr, None)
            have = getattr(mod, need, None)
            if isinstance(name, str) and name.isidentifier() and (isinstance(have, dict) if need == "HANDS"
                                                                  else callable(have)):
                out[group][name] = mod
    _cache = out
    return out


def describe():
    """The workshop's features in words, for the writers' prompts ('' when there are none): one line per type,
    saying where the writer puts it."""
    x = load()
    parts = []
    for g, (_a, _n, word, where) in GROUPS.items():
        if x[g]:
            parts.append(f"{word}s ({where}): " + "; ".join(f"{k} = {m.DESCRIBE}" for k, m in sorted(x[g].items())))
    return "\n".join(parts)


def names(group=None):
    """Every workshop feature name (or one group's)."""
    x = load()
    return set(x[group]) if group else {k for d in x.values() for k in d}
