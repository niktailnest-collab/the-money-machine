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
    SOUND = "riser"      + def make(sr, rng)            a new sound effect (returns a float numpy array)
and always:
    DESCRIBE = "one line: what it is and when to use it"  (shown to the writers so they can use it)
    SFX = "whoosh"       (optional: the sound when a graphic or effect appears)
"""
import importlib
import os
import pkgutil

_cache = None


def load():
    """{"graphics": {name: module}, "poses": {...}, "effects": {...}, "sounds": {...}}"""
    global _cache
    if _cache is not None:
        return _cache
    out = {"graphics": {}, "poses": {}, "effects": {}, "sounds": {}}
    _cache = out  # (set first: a feature file importing the engine never loads the workshop twice)
    for m in pkgutil.iter_modules([os.path.dirname(__file__)]):
        try:
            mod = importlib.import_module(f"engine.extras.{m.name}")
        except Exception as e:  # (a broken feature is left out, never a broken film)
            print(f"[extras] {m.name} skipped: {type(e).__name__} {e}", flush=True)
            continue
        if not isinstance(getattr(mod, "DESCRIBE", None), str):
            continue
        for attr, group, need in (("KIND", "graphics", "draw"), ("POSE", "poses", "HANDS"),
                                  ("EFFECT", "effects", "draw"), ("SOUND", "sounds", "make")):
            name = getattr(mod, attr, None)
            if isinstance(name, str) and name.isidentifier() and hasattr(mod, need):
                out[group][name] = mod
    _cache = out
    return out


def describe():
    """The workshop's features in words, for the writers' prompts ('' when there are none)."""
    x = load()
    parts = [f"{kind} ({g}): {m.DESCRIBE}" for g, d in (("graphic", x["graphics"]), ("gesture", x["poses"]),
                                                       ("effect", x["effects"]), ("sound", x["sounds"]))
             for kind, m in d.items()]
    return "; ".join(parts)
