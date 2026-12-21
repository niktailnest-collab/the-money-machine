"""Cartoon films: code-drawn characters (engine/puppet.py) acting on painted empty sets (owner, 18 Dec 2026).

The storyboard (style "cartoon") gives every beat one scene:
    beat["scene"] = {"who": {"tony": "desk", "leo": "right"},     # where each actor is (see SPOTS; add "young")
                     "acts": {"A03": ["shrug", "open"]},         # the speaker's gestures, spread over the line
                     "moods": {"A03": "surprised"},              # the speaker's face for that line
                     "react": {"A03": {"tony": "worried"}},      # optional: a listener's face
                     "enter": ["leo"],                           # optional: walks in at the start
                     "screen": "chart" | "code" | "phone" | "none",  # optional: what desk laptops show
                     "insert": {"kind": "number", "value": "$22,000"}}  # optional: a full-screen object instead
and beat["shots"] = [set id]; storyboard["shots"][set id] is the painted empty set ({"set": true, "light": ...}).

The camera is directed automatically, line by line: an establishing wide shot, then close-ups on whoever speaks and
two-shots between them, with slow pushes; narration stays wide. A vertical view (Shorts) follows the speaker.

    d = Director(sb, beats, set_paths, cues)     # beats: [{"t0","t1","shots","lines": [(id, start, end)], "scene"}]
    rgb = d.frame(t)                              # uint8 HxWx3 (1920x1080), or d.frame(t, vertical=True) (1080x1920)
"""
import math
import os
import random
import zlib

import cairocffi as cairo
import numpy as np

from engine import puppet as P
from engine import stage as S

W, H = 1920, 1080
UNITS_TALL = 580.0      # a standing character from hair to shoes, in puppet units
FACE_TO_FEET = 470.0
FACE_TO_DESK = 235.0

from engine.cartoon_spec import DESKS, INSERTS, LIGHTS, MOOD_NAMES, POSE_NAMES, SPOTS  # noqa: E402,F401

TALK_POSES = ["explain", "explain2", "open"]
LISTEN_POSES = ["idle", "cross", "think", "idle"]
YOUNG = {"height": 0.86, "top": "tshirt", "beard": False}


def h32(*xs):
    return zlib.crc32("|".join(map(str, xs)).encode())


def design_of(c, young=False):
    d = dict(c.get("design") or {}) if isinstance(c.get("design"), dict) else {}
    if young:
        d.update(YOUNG)
    base, out = P.Design(), {}
    for k, v in d.items():  # a hand-edited design with a wrong value ("height": "tall") keeps the default, never
        if k not in P.Design.__dataclass_fields__:  # crashes the render hours in
            continue
        v = tuple(v) if isinstance(v, list) else v
        want = getattr(base, k)
        if isinstance(want, tuple):
            ok = isinstance(v, tuple) and len(v) == len(want) and all(isinstance(x, (int, float)) for x in v)
        elif isinstance(want, bool):
            ok = isinstance(v, bool)
        elif isinstance(want, float):
            ok = isinstance(v, (int, float)) and not isinstance(v, bool) and 0.3 <= v <= 3
        else:
            ok = isinstance(v, type(want))
        if ok:
            out[k] = v
    return P.Design(**out)


def clean_scene(sc):
    """The scene with every field the shape the drawing expects (a hand edit or an old storyboard may have a string
    where a list goes): wrong shapes are dropped, never crash a render."""
    sc = sc if isinstance(sc, dict) else {}
    out = dict(sc)
    out["who"] = {a: p for a, p in sc["who"].items()} if isinstance(sc.get("who"), dict) else {}
    acts = sc.get("acts") if isinstance(sc.get("acts"), dict) else {}
    out["acts"] = {l: [p for p in ([v] if isinstance(v, str) else v if isinstance(v, list) else []) if isinstance(p, str)]
                   for l, v in acts.items()}
    moods = sc.get("moods") if isinstance(sc.get("moods"), dict) else {}
    out["moods"] = {l: m for l, m in moods.items() if isinstance(m, str)}
    react = sc.get("react") if isinstance(sc.get("react"), dict) else {}
    out["react"] = {l: {a: m for a, m in v.items() if isinstance(m, str)} for l, v in react.items() if isinstance(v, dict)}
    enter = sc.get("enter")
    out["enter"] = [enter] if isinstance(enter, str) else [a for a in enter if isinstance(a, str)] \
        if isinstance(enter, list) else []
    for k in ("screen", "light"):
        if not isinstance(sc.get(k), str):
            out.pop(k, None)
    from engine import shows as SH
    shows = sc.get("shows") if isinstance(sc.get("shows"), dict) else {}
    out["shows"] = {l: v for l, v in shows.items() if isinstance(v, dict) and v.get("kind") in SH.KINDS}
    from engine import extras
    X = extras.load()
    fx = sc.get("effects") if isinstance(sc.get("effects"), dict) else {}  # (the studio's own built effects)
    out["effects"], out["effect_labels"] = {}, {}
    for l, v in fx.items():  # {line: "name"} or {line: {"name": ..., "label": "short words"}}
        name = v.get("name") if isinstance(v, dict) else v
        if isinstance(name, str) and name in X["effects"]:
            out["effects"][l] = name
            lab = v.get("label") if isinstance(v, dict) else None
            if isinstance(lab, str) and lab.strip():
                out["effect_labels"][l] = lab.strip()[:40]
    props = sc.get("props") if isinstance(sc.get("props"), dict) else {}
    out["props"] = {}
    for l, v in props.items():  # {line: "coffee"} or {line: {"name": "coffee", "who": actor, "at": "hand"|"desk"}}
        v = {"name": v} if isinstance(v, str) else v
        if isinstance(v, dict) and isinstance(v.get("name"), str) and v["name"] in X["props"]:
            out["props"][l] = {"name": v["name"], **({"who": v["who"]} if isinstance(v.get("who"), str) else {}),
                               **({"at": v["at"]} if v.get("at") in ("hand", "desk") else {})}
    if not (isinstance(sc.get("transition"), str) and sc["transition"] in X["transitions"]):
        out.pop("transition", None)
    return out


WORKPLACES = ("office", "co-working", "coworking", "workspace", "studio", "lab", "library", "classroom")


def resolve_spots(who, workplace=True):
    """{"tony": "desk", "leo": "right young"} -> {actor: (spot, young)}; unknown or clashing spots are fixed.
    Outside a workplace only one person sits at a desk; the others stand, so their gestures read (18 Dec 2026:
    TypingMind had the friend at a second desk with a laptop in a cafe and a bedroom, and everyone sat)."""
    if not workplace:
        seated = [a for a, s in who.items() if any(w in str(s).lower().replace("-", "_").split()
                                                   for w in ("desk", "desk_left", "desk_right"))]
        for a in seated[1:]:
            who = dict(who, **{a: " ".join(w for w in str(who[a]).split() if not w.startswith("desk")) or "right"})
    out, taken = {}, set()
    free = ["left", "right", "centre", "back_left", "back_right"]
    for aid, spec in list(who.items())[:4]:  # at most 4 people in a scene
        words = str(spec or "").lower().replace("-", "_").split()
        young = "young" in words
        spot = next((w for w in words if w in SPOTS), None)
        if spot in DESKS and any(o in DESKS for o in taken):
            spot = next((d for d in ("desk_left", "desk_right") if d not in taken), None)
        if spot is None or spot in taken:
            spot = next((f for f in free if f not in taken), "centre")
        taken.add(spot)
        out[aid] = (spot, young)
    desks = [a for a, (s, _) in out.items() if s == "desk"]
    if desks and len(out) > 1:  # a desk beside people standing: move it to one side so nobody stands in it
        standing = [s for s, _ in out.values() if s not in DESKS]
        side = "desk_left" if sum(s.endswith("right") for s in standing) >= sum(s.endswith("left") for s in
                                                                                  standing) else "desk_right"
        if any(s == side for s, _ in out.values()):  # (another desk is already on that side)
            side = "desk_right" if side == "desk_left" else "desk_left"
        out[desks[0]] = (side, out[desks[0]][1])
        near = ("left", "back_left", "centre") if side == "desk_left" else ("right", "back_right", "centre")
        far = ["right", "back_right"] if side == "desk_left" else ["left", "back_left"]
        taken = {s for s, _ in out.values()}
        for a, (s, y) in list(out.items()):  # people standing where the desk now is move to the other side
            if s in near:
                free = [f for f in far if f not in taken]
                if free:
                    taken.discard(s)
                    out[a] = (free[0], y)
                    taken.add(free[0])
    return _apart(out)


def _apart(out, gap=0.19):
    """Nobody drawn on top of somebody else (21 Dec 2026: Polsia had Ben standing at "right" behind Leo at the right
    desk, because the home rule turned Ben's desk into a plain "right"): anyone closer than `gap` to a person already
    placed moves to the free spot farthest from the others (seated people keep their desks)."""
    order = sorted(out, key=lambda a: not SPOTS[out[a][0]][3])  # seated first: they keep their place
    placed = {}
    for a in order:
        spot, young = out[a]
        xs = [SPOTS[s][0] for s, _ in placed.values()]
        if any(abs(SPOTS[spot][0] - x) < gap for x in xs):
            free = [f for f in ("left", "right", "back_left", "back_right", "centre")
                    if f not in {s for s, _ in placed.values()} and all(abs(SPOTS[f][0] - x) >= gap for x in xs)]
            if free:
                spot = max(free, key=lambda f: min(abs(SPOTS[f][0] - x) for x in xs))
        placed[a] = (spot, young)
    return {a: placed[a] for a in out}


class Scene:
    """One beat on one set."""

    def __init__(self, sb, beat, set_surface, cues):
        sc = clean_scene(beat.get("scene"))
        self.sc = sc
        self.sb = sb
        self.t0, self.t1 = beat["t0"], beat["t1"]
        self.lines = [(lid, vs, max(vs, ve)) for lid, vs, ve in beat.get("lines") or []]
        self.spk = {l["id"]: l["spk"] for l in sb["lines"]}
        self.bg = set_surface
        shot = sb["shots"].get(beat["shots"][0], {})
        lt = sc.get("light") or shot.get("light")
        self.light = LIGHTS.get(lt) if isinstance(lt, str) else None
        self.cues = cues
        chars = sb["chars"]
        place = str(shot.get("prompt", "")).split(".")[0].lower()
        spots = resolve_spots({a: s for a, s in sc["who"].items() if a in chars and a != "narr"},
                              workplace=any(w in place for w in WORKPLACES) and "home" not in place)
        self.actors = {}
        for aid, (spot, young) in spots.items():
            x, y, h, seated = SPOTS[spot]
            self.actors[aid] = {"x": x, "y": y, "h": h * (0.9 if young else 1.0), "seated": seated, "spot": spot,
                                "design": design_of(chars[aid], young)}
        for aid, a in self.actors.items():  # face the others (or the middle of the room when alone)
            others = [o["x"] for k, o in self.actors.items() if k != aid]
            tx = sum(others) / len(others) if others else 0.5
            a["facing"] = 1 if tx >= a["x"] else -1
            if aid in sc["enter"] and not a["seated"]:
                a["from"] = -0.15 if a["x"] < 0.5 else 1.15
        self.main = next(iter(self.actors), None)
        self.windows = self._show_windows()
        self.shots = self._direct()
        ins = sc.get("insert")
        from engine import extras
        self.transition = extras.load()["transitions"].get(sc.get("transition") or "")
        self.insert = ins if isinstance(ins, dict) and isinstance(ins.get("kind"), str) and ins["kind"] in INSERTS else None
        if self.insert and self.insert["kind"] == "text" and len(str(self.insert.get("value", "")).split()) > 6:
            self.insert = None  # (a long quote on screen only repeats the caption under it: the actors play it)

    # ------------------------------------------------------------ camera
    def face(self, aid):
        a = self.actors[aid]
        s = a["h"] * H / UNITS_TALL
        fy = a["y"] * H - (FACE_TO_DESK if a["seated"] else FACE_TO_FEET) * s
        return a["x"], fy / H

    def _show_windows(self):
        """When each line's explainer graphic is on screen (engine/shows.py). Narration shows it from the start
        (all of a short line; about the first 60% of a long one, then back to the people); dialogue shows the
        people first and the graphic in its second half."""
        out = []
        for lid, vs, ve in self.lines:
            show = self.sc.get("shows", {}).get(lid)
            if not show:
                continue
            dur = max(0.3, ve - vs)
            if self.spk.get(lid) not in self.actors:  # narration
                w0, w1 = vs - 0.1, (ve if dur <= 6.5 else vs + max(4.0, 0.6 * dur))
            else:
                w0, w1 = (vs + 0.35 * dur, ve) if dur > 3.0 else (vs - 0.1, ve)
            out.append((w0, w1 + 0.1, show))
        return out

    def effect_at(self, t):
        """A workshop effect over the line being said: (module, progress 0..1) or None."""
        from engine import extras
        for lid, vs, ve in self.lines:
            name = self.sc.get("effects", {}).get(lid)
            if name and vs - 0.1 <= t < ve:
                return extras.load()["effects"].get(name), (t - vs) / max(0.3, ve - vs)
        return None

    def effect_label(self, t):
        for lid, vs, ve in self.lines:
            if self.sc.get("effects", {}).get(lid) and vs - 0.1 <= t < ve:
                return self.sc.get("effect_labels", {}).get(lid, "")
        return ""

    def held_time(self, t):
        """The moment the picture shows: an effect with HOLD (a freeze-frame) stops the picture at that point of
        its line until the line ends (captions and the effect itself go on)."""
        fx = self.effect_at(t)
        hold = getattr(fx[0], "HOLD", None) if fx and fx[0] is not None else None
        if isinstance(hold, (int, float)) and not isinstance(hold, bool) and 0 <= hold < 1 and fx[1] > hold:
            lid, vs, ve = next(((l, a, b) for l, a, b in self.lines if a - 0.1 <= t < b), (None, t, t))
            return vs + hold * max(0.3, ve - vs)
        return t

    def cut(self):
        """When this scene's picture takes over from the one before: the film (studio/film.py) fades scenes in just
        before their start; Director.scene_at (trailers, Shorts) switches 0.7 s early, or here when the scene has
        a transition, so the switch is hidden under it."""
        return self.t0 - 0.1 if self.transition is not None else self.t0 - 0.7

    def transition_window(self):
        if self.transition is None:
            return None
        d = getattr(self.transition, "DURATION", 0.8)
        d = min(1.5, max(0.3, d)) if isinstance(d, (int, float)) else 0.8
        return self.cut() - d / 2, self.cut() + d / 2

    def prop_for(self, aid, t):
        """The workshop prop this actor holds (or has on their desk) at time t: from the line it is given on until
        the scene ends or another prop replaces it. Given to the speaker (narration: the main actor) unless
        "who" says otherwise. ("*" as the line: the whole scene.)"""
        props, cur = self.sc.get("props") or {}, None
        if "*" in props and props["*"].get("who", self.main) == aid:
            cur = props["*"]
        for lid, vs, ve in self.lines:
            p = props.get(lid)
            if not p or vs - 0.1 > t:
                continue
            spk = self.spk.get(lid)
            who = p.get("who") if p.get("who") in self.actors else spk if spk in self.actors else self.main
            if who == aid:
                cur = p
        return cur

    def show_at(self, t):
        return next(((w0, w1, sh) for w0, w1, sh in self.windows if w0 <= t < w1), None)

    def events(self):
        """Sound effects that go with what's on screen: [(time, sfx kind)]."""
        from engine import shows as SH
        from engine import style
        ev = [(w0 + 0.05, SH.SFX.get(sh["kind"], "click")) for w0, w1, sh in self.windows]
        whoosh = style.of(self.sb)["cut_whoosh"]
        if whoosh:  # (a strategist trial: a soft whoosh on some camera cuts)
            ev += [(s[0] + 0.02, "whoosh") for s in self.shots[1:] if not s[5] and s[0] > self.t0
                   and h32(round(s[0], 2), "wh") % 100 < whoosh * 100]
        from engine import extras
        for lid, vs, ve in self.lines:
            m = extras.load()["effects"].get(self.sc.get("effects", {}).get(lid) or "")
            if m is not None and isinstance(getattr(m, "SFX", None), str):
                ev.append((vs, m.SFX))
        for lid, vs, ve in self.lines:  # a prop's sound when it is first handed over
            p = (self.sc.get("props") or {}).get(lid)
            m = extras.load()["props"].get(p["name"]) if p else None
            if m is not None and isinstance(getattr(m, "SFX", None), str):
                ev.append((vs, m.SFX))
        tw = self.transition_window()
        if tw and isinstance(getattr(self.transition, "SFX", None), str):
            ev.append((max(0.0, tw[0]), self.transition.SFX))
        if self.insert:
            ev.append((self.t0 + 0.05, {"number": "chime", "date": "paper", "phone": "ping"}.get(
                self.insert["kind"], "click")))
        return ev

    def _direct(self):
        """Camera set-ups: [(from time, zoom, centre x, centre y, kind, glide)]. A new set-up at every line and,
        inside long lines, about every 4 seconds (19 Dec 2026: something should change on screen every few
        seconds), alternating close / two-shot / wide / medium so it never sits still."""
        from engine import style
        sty = style.of(self.sb)  # (camera rhythm, close-ups and moves can be tuned by the strategist's trials)
        close_pc, glide_pc = int(sty["close_share"] * 100), int(sty["glide_share"] * 100)
        shots, last = [], None
        n_act = len(self.actors)
        for i, (lid, vs, ve) in enumerate(self.lines):
            spk = self.spk.get(lid)
            dur = max(0.3, ve - vs)
            n_seg = max(1, int(round(dur / sty["camera_secs"])))
            for j in range(n_seg):
                r = h32(lid, j) % 100
                at = vs + dur * j / n_seg
                if i == 0 and j == 0 or not n_act:
                    kind = "wide"
                elif spk in self.actors and n_act > 1:
                    kind = ("close" if (last != "close" and r < close_pc + 25) or r < close_pc // 2 else "two") \
                        if j == 0 else ("two" if last == "close" else "close")
                elif spk in self.actors:
                    kind = "medium" if last != "medium" else "wide"
                else:  # narration: wide and medium on the main actor, by turns
                    kind = "medium" if (self.main and last == "wide" and (j or r < 60)) else "wide"
                if kind == "wide":
                    z, cx, cy = 1.0 + (r % 5) / 100, 0.5, 0.5
                elif kind == "medium":
                    fx, fy = self.face(spk if spk in self.actors else self.main)
                    z, cx, cy = 1.28, fx, fy + 0.24
                elif kind == "close":
                    who = spk if spk in self.actors else self.main
                    fx, fy = self.face(who)
                    z, cx, cy = 1.55 + (r % 3) * 0.05, fx + self.actors[who]["facing"] * 0.06, fy + 0.17
                else:  # two-shot
                    xs = [a["x"] for a in self.actors.values()]
                    z, cx, cy = 1.14, (min(xs) + max(xs)) / 2, 0.5
                # now and then the camera moves to the next set-up instead of cutting (never on the first one)
                glide = 0.0
                if shots and shots[-1][4] != kind and h32(lid, j, "glide") % 100 < (
                        glide_pc if j == 0 else min(90, glide_pc + 25)) \
                        and dur / n_seg > 1.6:
                    glide = 0.8
                shots.append(((vs - 0.12 if j == 0 else at) if (i or j) else self.t0 - 1, z, cx, cy, kind, glide))
                last = kind
        return shots or [(self.t0 - 1, 1.0, 0.5, 0.5, "wide", 0.0)]

    def _setup(self, i, t):
        """Zoom and centre of set-up i at time t (a slow push through every set-up)."""
        cur = self.shots[i]
        start = max(cur[0], self.t0)
        nxt = self.shots[i + 1][0] if i + 1 < len(self.shots) else self.t1
        u = min(1.0, max(0.0, (t - start) / max(0.5, nxt - start)))
        return cur[1] * (1 + 0.035 * u), cur[2], cur[3]

    def camera(self, t, vertical=False, speaker=None):
        i = max([k for k, s in enumerate(self.shots) if s[0] <= t] or [0])
        cur = self.shots[i]
        z, cx, cy = self._setup(i, t)
        g = cur[5] if len(cur) > 5 else 0.0
        if g and i and t < cur[0] + g:  # an eased move from where the last set-up ended
            z0, cx0, cy0 = self._setup(i - 1, cur[0])
            k = (t - cur[0]) / g
            z, cx, cy = P.ease(z0, z, k), P.ease(cx0, cx, k), P.ease(cy0, cy, k)
        z *= 1.0 + min(0.045, 0.011 * max(0.0, t - cur[0]))  # a slow push-in inside every set-up (never static)
        vis = 1.0
        if vertical:  # Shorts: a narrow window that follows whoever speaks (or the main actor)
            vis = (1080 / (1920 / H)) / W
            who = speaker if speaker in self.actors else self.main
            if who:
                fx, fy = self.face(who)
                fx = self._x(self.actors[who], t - self.t0)[0]  # (someone walking in is followed)
                # (21 Dec 2026: people are smaller now, so the upright frame comes ~17% closer to keep them filling it)
                cx, cy, z = fx + self.actors[who]["facing"] * 0.02, fy + 0.23, max(1.17, min(1.4, z * 1.17))
            else:
                cx, cy, z = 0.5, 0.5, 1.0
        hw, hh = 0.5 * vis / z, 0.5 / z
        return z, min(1 - hw, max(hw, cx)), min(1 - hh, max(hh, cy))

    # ------------------------------------------------------------ drawing
    def line_start(self, lid):
        return next((vs for l, vs, ve in self.lines if l == lid), self.t0)

    def line_before(self, lid):
        ids = [l[0] for l in self.lines]
        i = ids.index(lid) if lid in ids else 0
        return self.lines[i - 1] if i > 0 else None

    def line_at(self, t):
        cur = None
        for lid, vs, ve in self.lines:
            if vs - 0.05 <= t:
                cur = (lid, vs, ve)
        return cur or (self.lines[0] if self.lines else (None, self.t0, self.t1))

    def pose_for(self, aid, lid, tl, dur):
        spk = self.spk.get(lid)
        acts = self.sc["acts"]
        a = self.actors[aid]
        if lid is not None and (spk == aid or (spk not in self.actors and aid == self.main)):
            seq = [p for p in (acts.get(lid) or []) if p in POSE_NAMES][:4]
            pr = self.prop_for(aid, self.line_start(lid))
            if not seq and pr and pr.get("at", "desk" if a["seated"] else "hand") == "hand" and "hold_up" in POSE_NAMES:
                seq = ["hold_up"]  # (showing what they hold, when the line has no gesture of its own)
            if not seq:
                seq = ["type"] if a["seated"] and spk != aid else \
                    [TALK_POSES[h32(lid, k) % 3] for k in range(1 + int(max(0.0, dur) // 2.5))][:3]
        else:
            seq = ["type"] if a["seated"] and h32(aid, lid) % 3 == 0 else [LISTEN_POSES[h32(aid, lid) % 4]]
        return S.pose_at(seq, max(0.0, tl), max(0.6, dur))

    def mood_for(self, aid, lid):
        spk = self.spk.get(lid)
        if spk == aid or (spk not in self.actors and aid == self.main):
            m = self.sc["moods"].get(lid)
        else:
            m = self.sc["react"].get(lid, {}).get(aid)
        return m if m in MOOD_NAMES else "neutral"

    def _x(self, a, ts):
        if "from" not in a or ts >= 1.6:
            return a["x"], None
        u = max(0.0, ts) / 1.6
        return a["from"] + (a["x"] - a["from"]) * P.ease(0, 1, u), ts * 2 * math.pi * 1.6

    def draw_world(self, ctx, t):
        lid, vs, ve = self.line_at(t)
        tl, dur = t - vs, ve - vs
        spk = self.spk.get(lid)
        speaking = vs <= t < ve
        ts = t - self.t0
        info = self.bg.info()
        for aid, a in self.actors.items():  # soft contact shadows on the floor
            if not a["seated"]:
                s = a["h"] * H / UNITS_TALL
                S.soft_shadow(ctx, self._x(a, ts)[0] * W + 10 * s * a["facing"], a["y"] * H + 4 * s,
                              150 * s * a["design"].width, 24 * s, 0.38)
        for aid, a in sorted(self.actors.items(), key=lambda kv: kv[1]["y"]):
            x, walk = self._x(a, ts)
            s = a["h"] * H / UNITS_TALL
            pose = self.pose_for(aid, lid, tl, dur)
            prev = self.line_before(lid)
            if prev is not None and 0 <= tl < 0.45:  # ease into the new line's gesture from where the last one ended
                # (worked out from the times, not remembered from the frame before: film parts, trailers and
                # thumbnails draw moments out of order and must get the same picture)
                pose = P.blend(self.pose_for(aid, prev[0], prev[2] - prev[1], prev[2] - prev[1]), pose, tl / 0.45)
            if walk is not None:
                pose = dict(P.POSES["idle"])
                pose["ly"] += math.sin(walk) * 22
                pose["lx"] += math.sin(walk) * 26
                pose["ry"] -= math.sin(walk) * 22
                pose["rx"] -= math.sin(walk) * 26
            pr = self.prop_for(aid, t)
            from engine import extras
            pm = extras.load()["props"].get(pr["name"]) if pr else None
            at = (pr.get("at") or ("desk" if a["seated"] else "hand")) if pm else ""
            if at == "desk" and not a["seated"]:
                at = "hand"  # (no desk to put it on)
            st = P.State(pose=pose, emotion=self.mood_for(aid, lid), facing=a["facing"], walk=walk,
                         legs=not a["seated"],
                         prop=(lambda m: lambda c, px, py, k: m.draw(c, px, py, k, t))(pm) if at == "hand" else
                         "phone" if self.sc.get("screen") == "phone" and not a["seated"] and spk != aid else "")
            seed = h32(aid) % 1000
            st.blink = S.blink_at(seed, t)
            st.breath = t * 2 * math.pi / 3.6 + h32(aid) % 7
            st.type_phase = t * 2 * math.pi * 3.2
            # idle life: a slow weight shift and a drifting head (never quite still, never distracting)
            st.sway = (0.5 if a["seated"] else 1.3) * math.sin(t * 2 * math.pi / 6.3 + seed)
            st.head_tilt = 1.8 * math.sin(t * 2 * math.pi / 4.7 + seed * 0.37)
            if speaking and spk == aid:
                pose = dict(pose, lean=pose.get("lean", 0) + 3.0 * min(1.0, tl / 0.5))  # leans into what they say
                st.pose = pose
                st.mouth = S.mouth_at(self.cues.get(lid, []), tl)
                st.head_tilt += 2.2 * math.sin(t * 2.1 + seed)
                if st.mouth not in ("X", "A"):
                    st.nod = 2.5 * math.sin(t * 7.0)
            if spk in self.actors and spk != aid:
                st.look = 0.8
                if speaking and int(tl / 1.7) % 2 and (tl % 1.7) < 0.5:  # the listener nods now and then
                    st.nod = 3.0 * math.sin((tl % 1.7) / 0.5 * math.pi)
            fy = a["y"] * H - (FACE_TO_DESK if a["seated"] else FACE_TO_FEET) * s
            # each actor (with their chair, desk and laptop) on a layer clipped to them: the set light tints only
            # that layer, and a rim of the set's key light traces the character's edge
            desk_w = 0.36 * W * a["h"] / 0.62
            hw = max(330 * s, desk_w / 2 + 12) if a["seated"] else 330 * s
            ctx.save()
            ctx.rectangle(x * W - hw, fy - 170 * s, 2 * hw, (H * 1.2 - fy + 170 * s) if a["seated"] else 680 * s)
            ctx.clip()
            ctx.push_group()
            if a["seated"]:
                S.chair(ctx, x * W - a["facing"] * 6 * s, a["y"] * H, 200 * s * a["design"].width,
                        P.shade(info["tone"], 0.45))
            ctx.push_group()
            P.LIGHT["room"] = info["side"]
            P.draw(ctx, a["design"], x * W, fy, s, t, st)
            body = ctx.pop_group()
            ctx.set_source(body)
            ctx.paint()
            _rim(ctx, body, info, s)
            _room_light(ctx, body, info, x * W, fy, s, a["seated"])
            if a["seated"]:
                S.desk(ctx, x * W, a["y"] * H, desk_w, info["desk"])
                scr = self.sc.get("screen") or "blank"
                if scr not in ("none", "phone"):
                    S.laptop(ctx, x * W + a["facing"] * 45 * s, a["y"] * H, 175 * s, t,
                             screen=scr if scr in ("chart", "code") else "blank")
                if at == "desk":  # a workshop prop standing on the desk, beside the laptop
                    px = x * W - a["facing"] * min(165 * s, desk_w * 0.36)
                    S.soft_shadow(ctx, px, a["y"] * H + 2, 50 * s, 8 * s, 0.3)
                    try:
                        ctx.save()
                        pm.draw(ctx, px, a["y"] * H - 40 * s, 0.8 * s, t)
                        ctx.restore()
                    except Exception as e:  # (a broken prop never stops a film)
                        ctx.restore()
                        print(f"[cartoon] prop failed: {type(e).__name__}", flush=True)
            if self.light:
                ctx.set_operator(cairo.OPERATOR_ATOP)
                ctx.set_source_rgba(*self.light)
                ctx.paint()
                ctx.set_operator(cairo.OPERATOR_OVER)
            ctx.pop_group_to_source()
            ctx.paint()
            ctx.restore()

    def draw_insert(self, ctx, t, fw, fh):
        """A full-frame object (a big number, a date, a phone, a chart, code) over the dimmed set."""
        ins = self.insert
        k = min(1.0, max(0.0, (t - self.t0) / 0.5))
        ctx.set_source_rgba(0.04, 0.04, 0.07, 0.6)
        ctx.paint()
        s = min(fw, fh) / 1080 * (0.92 + 0.08 * P.ease(0, 1, k))
        val = str(ins.get("value", ""))[:60]
        kind = ins["kind"]
        ctx.save()
        ctx.translate(fw / 2, fh * 0.46)
        ctx.scale(s, s)
        if kind in ("number", "text"):
            size = 150 if kind == "number" else 84
            lines = S.wrap(ctx, val, size, 1500 if fw > fh else 900)[:3]
            for i, ln in enumerate(lines):
                y = (i - (len(lines) - 1) / 2) * size * 1.15 + size * 0.35
                S._text(ctx, ln, 4, y + 6, size, (0, 0, 0), bold=True, align="center")
                S._text(ctx, ln, 0, y, size, (1.0, 0.86, 0.45) if kind == "number" else (1, 1, 1), bold=True,
                        align="center")
        elif kind == "date":
            P._rrect(ctx, -230, -260, 460, 480, 34)
            P._fill_stroke(ctx, (0.98, 0.97, 0.94), 8)
            ctx.rectangle(-226, -256, 452, 120)
            ctx.set_source_rgb(0.85, 0.25, 0.25)
            ctx.fill()
            parts = val.split()
            big = next((p for p in parts if p.isdigit() and len(p) <= 2), parts[0] if parts else "")
            rest = " ".join(p for p in parts if p != big)
            S._text(ctx, rest.upper()[:16], 0, -175, 58, (1, 1, 1), bold=True, align="center")
            S._text(ctx, big[:4], 0, 110, 210 if len(big) <= 2 else 150, (0.15, 0.15, 0.2), bold=True, align="center")
        elif kind == "phone":
            P._rrect(ctx, -220, -420, 440, 840, 60)
            P._fill_stroke(ctx, (0.12, 0.13, 0.17), 8)
            P._rrect(ctx, -195, -390, 390, 780, 40)
            ctx.set_source_rgb(0.20, 0.24, 0.34)
            ctx.fill()
            y0 = -250 + 30 * (1 - k)
            P._rrect(ctx, -175, y0, 350, 190, 26)
            ctx.set_source_rgba(1, 1, 1, 0.95 * k)
            ctx.fill()
            for i, ln in enumerate(S.wrap(ctx, val, 38, 300)[:3]):
                S._text(ctx, ln, -150, y0 + 55 + i * 46, 38, (0.1, 0.1, 0.15), bold=i == 0)
        else:  # chart / code: a big laptop screen
            S.laptop(ctx, 0, 330, 900, 0, screen=kind, glow=0)
            if kind == "chart" and val:
                S._text(ctx, val, -330, -250, 90, (0.12, 0.14, 0.2), bold=True)
        ctx.restore()


class Director:
    """Draws any moment of a cartoon film: wide (1920x1080) or vertical (1080x1920, for Shorts)."""

    def __init__(self, sb, beats, set_paths, cues):
        self.sb, self.set_paths, self.cues = sb, set_paths, cues
        self.sets, self.scenes = {}, []
        self.surf, self.ctx = {}, {}
        for b in beats:
            self.add(b)

    def add(self, b):
        """Adds a beat's scene (None if it has no set). A beat with no lines (a pause) still shows its set and
        people. A set whose picture is missing gets a plain backdrop (never a black hole). Sets load on first use."""
        if not b.get("shots"):
            return None
        sid = b["shots"][0]
        if sid not in self.sets:
            if sid not in self.set_paths:
                print(f"[cartoon] set {sid}: no picture, using a plain backdrop", flush=True)
            self.sets[sid] = _LazySet(self.set_paths.get(sid))
        sc = Scene(self.sb, b, self.sets[sid], self.cues)
        self.scenes.append(sc)
        return sc

    def release(self, t):
        """Frees set pictures not on screen around time t (long films keep memory low). A set the story returns to
        much later is loaded again then (a fraction of a second), rather than held in memory all film long."""
        need = {id(s.bg) for s in self.scenes if s.t1 + 1 >= t and s.t0 - 2 <= t}
        for ls in self.sets.values():
            if id(ls) not in need:
                ls.surface = ls._soft = None

    def scene_at(self, t):
        cur = None
        for s in self.scenes:
            if s.cut() <= t:
                cur = s
        return cur

    def frame(self, t, vertical=False, scene=None, size=None):
        """size: (width, height) of the picture when it isn't the full 1920x1080 / 1080x1920 (FAST previews)."""
        fw, fh = size or ((1080, 1920) if vertical else (W, H))
        if (fw, fh) not in self.surf:
            self.surf[(fw, fh)] = cairo.ImageSurface(cairo.FORMAT_ARGB32, fw, fh)
            self.ctx[(fw, fh)] = cairo.Context(self.surf[(fw, fh)])
        surf, ctx = self.surf[(fw, fh)], self.ctx[(fw, fh)]
        sc = scene or self.scene_at(t)
        ctx.set_operator(cairo.OPERATOR_OVER)  # (a clean start: nothing left over from the frame before)
        ctx.set_source_rgb(0, 0, 0)
        ctx.paint()
        if sc is None:
            return _rgb(surf, fw, fh)
        real_t = t
        t = sc.held_time(t) if not sc.insert else t  # (a freeze-frame effect holds the picture)
        lid, vs, ve = sc.line_at(t)
        z, cx, cy = sc.camera(t, vertical, sc.spk.get(lid))
        ctx.save()
        ctx.translate(fw / 2, fh / 2)
        ctx.scale(z * fh / H, z * fh / H)
        ctx.translate(-cx * W, -cy * H)
        # the set covers the world with a margin and moves a little less than the actors (depth)
        bg = sc.bg.get()
        ctx.save()
        ctx.translate(-0.05 * W + (cx - 0.5) * W * 0.08, -0.05 * H + (cy - 0.5) * H * 0.08)
        ctx.scale(W * 1.1 / bg.get_width(), H * 1.1 / bg.get_height())
        ctx.set_source_surface(bg, 0, 0)
        ctx.get_source().set_filter(cairo.FILTER_GOOD)
        ctx.get_source().set_extend(cairo.EXTEND_PAD)  # never show the last frame's pixels at an edge
        ctx.paint()
        ctx.restore()
        show = None if sc.insert else sc.show_at(t)
        # depth of field: the set softens a little in wide shots and more in close ones, so the actors stand out;
        # behind an explainer graphic it is fully soft
        soft = 0.0 if sc.insert else 1.0 if show else min(0.85, 0.3 + max(0.0, z * fh / H - 1.0) * 0.9)
        if soft > 0.02:
            blur = sc.bg.soft()
            ctx.save()
            ctx.translate(-0.05 * W + (cx - 0.5) * W * 0.08, -0.05 * H + (cy - 0.5) * H * 0.08)
            ctx.scale(W * 1.1 / blur.get_width(), H * 1.1 / blur.get_height())
            ctx.set_source_surface(blur, 0, 0)
            ctx.get_source().set_filter(cairo.FILTER_BILINEAR)
            ctx.get_source().set_extend(cairo.EXTEND_PAD)
            ctx.paint_with_alpha(soft)
            ctx.restore()
        if not sc.insert and not show:
            sc.draw_world(ctx, t)
        ctx.restore()
        if sc.insert:
            sc.draw_insert(ctx, t, fw, fh)
        fxa = None if sc.insert else sc.effect_at(real_t)
        if fxa and fxa[0] is not None:  # a workshop effect over the frame (never allowed to stop a film)
            try:
                ctx.save()
                kw = {"label": sc.effect_label(real_t)} if _takes_label(fxa[0]) else {}
                fxa[0].draw(ctx, real_t, min(1.0, max(0.0, fxa[1])), fw, fh, **kw)
                ctx.restore()
            except Exception as e:
                print(f"[cartoon] effect failed: {type(e).__name__}", flush=True)
                ctx.restore()
        if show and not sc.insert:  # the narration shows what it says (engine/shows.py)
            from engine import shows as SH
            w0, w1, sh = show
            ctx.set_source_rgba(0.04, 0.05, 0.09, 0.55)
            ctx.paint()
            # (the animation plays out in the first 2.4 s at most, so a number has landed before the line ends)
            SH.draw(ctx, sh, (t - w0) / 0.35, (t - w0) / min(2.4, max(0.5, w1 - w0)), fw, fh)
        tr = self.transition_at(real_t)
        if tr:  # a workshop transition over the cut between two scenes (never allowed to stop a film)
            try:
                ctx.save()
                tr[0].draw(ctx, tr[1], fw, fh)
                ctx.restore()
            except Exception as e:
                ctx.restore()
                print(f"[cartoon] transition failed: {type(e).__name__}", flush=True)
        return _rgb(surf, fw, fh)

    def transition_at(self, t):
        """(transition module, progress 0..1) when t is inside a scene's opening transition, else None."""
        for s in self.scenes:
            w = s.transition_window()
            if w and w[0] <= t < w[1]:
                return s.transition, (t - w[0]) / (w[1] - w[0])
        return None

    def events(self):
        """Every sound effect of the film: [(time, sfx kind)], sorted."""
        return sorted(e for sc in self.scenes for e in sc.events())


_LABEL_OK = {}


def _takes_label(mod):
    """Does this workshop effect take a label= (its scene's short words)?"""
    if mod not in _LABEL_OK:
        import inspect
        try:
            ps = inspect.signature(mod.draw).parameters
            _LABEL_OK[mod] = "label" in ps or any(p.kind == p.VAR_KEYWORD for p in ps.values())
        except (TypeError, ValueError):
            _LABEL_OK[mod] = False
    return _LABEL_OK[mod]


class _LazySet:
    """A painted set, loaded on first use, with a blurred copy (depth of field) and what its light looks like."""

    def __init__(self, path):
        self.path, self.surface, self._soft, self._info = path, None, None, None

    def get(self):
        if self.surface is None:
            try:
                self.surface = load_set(self.path)
            except Exception as e:  # (a broken or missing picture: a plain backdrop, not a crashed film)
                print(f"[cartoon] set {self.path}: {type(e).__name__}, using a plain backdrop", flush=True)
                self.surface = plain_set()
        return self.surface

    def soft(self):
        if self._soft is None:
            try:
                self._soft = soft_set(self.path)
            except Exception:  # (broken or missing picture: the plain backdrop, unblurred)
                self._soft = self.get()
        return self._soft

    def info(self):
        if self._info is None:
            try:
                self._info = set_info(self.path)
            except Exception:  # (broken or missing picture: neutral light, plain wood)
                self._info = {"side": 1, "rim": (1.0, 1.0, 1.0), "rim_k": 0.0, "tone": (0.5, 0.5, 0.5),
                              "desk": (0.55, 0.38, 0.25)}
        return self._info


def _room_light(ctx, body, info, x, fy, s, seated):
    """The room's light across a person (21 Dec 2026: flat-lit characters looked pasted onto the painted rooms):
    brighter on the side the set's light comes from, darker away from it and towards the floor, and a touch of the
    room's own colour over all of it. Only on the person (their own layer), never outside them."""
    side, rim, tone = info["side"], info["rim"], info["tone"]
    dark = tuple(max(0.0, v * 0.35) for v in tone)
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ATOP)
    g = cairo.LinearGradient(x + side * 170 * s, 0, x - side * 170 * s, 0)  # across: light side -> shadow side
    g.add_color_stop_rgba(0, *rim, 0.14)
    g.add_color_stop_rgba(0.55, *rim, 0.0)
    g.add_color_stop_rgba(1, *dark, 0.24)
    ctx.set_source(g)
    ctx.mask(body)
    if not seated:  # down: the legs sit in the room's shade, the face stays clear
        v = cairo.LinearGradient(0, fy + 150 * s, 0, fy + 480 * s)
        v.add_color_stop_rgba(0, *dark, 0.0)
        v.add_color_stop_rgba(1, *dark, 0.32)
        ctx.set_source(v)
        ctx.mask(body)
    ctx.set_source_rgba(*tone, 0.06)  # the room's colour, lightly
    ctx.mask(body)
    ctx.restore()


def _rim(ctx, body, info, s):
    """A thin rim of the set's key light just inside the character's outline on the lit side: the silhouette
    pulled back from the light by the outline's width, minus the same pulled back a little further (two small
    composites on the character's own layer; the dark outline stays clean)."""
    side, col, k = info["side"], info["rim"], info["rim_k"]
    if k <= 0.01:
        return
    lw = P.LW * s
    m = ctx.get_matrix().xx  # whole-pixel offsets on the device keep the masks on pixman's fast path
    px = lambda v: round(v * m) / m
    ctx.push_group()
    ctx.save()
    ctx.translate(px(-side * lw * 1.05), px(lw * 0.5))
    ctx.set_source_rgba(*col, k)
    ctx.mask(body)
    ctx.restore()
    ctx.set_operator(cairo.OPERATOR_DEST_OUT)
    ctx.save()
    ctx.translate(px(-side * (lw * 1.05 + 3.6 * s)), px(lw * 0.5 + 1.8 * s))
    ctx.set_source_rgba(0, 0, 0, 1)
    ctx.mask(body)
    ctx.restore()
    ctx.set_operator(cairo.OPERATOR_IN)  # never outside the character
    ctx.set_source(body)
    ctx.paint()
    ctx.set_operator(cairo.OPERATOR_OVER)
    ctx.pop_group_to_source()
    ctx.paint()


def plain_set():
    """A soft dark-blue gradient wall and floor, for a set whose picture is missing."""
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 480, 270)
    ctx = cairo.Context(s)
    g = cairo.LinearGradient(0, 0, 0, 270)
    g.add_color_stop_rgb(0, 0.30, 0.34, 0.45)
    g.add_color_stop_rgb(0.72, 0.22, 0.25, 0.34)
    g.add_color_stop_rgb(0.721, 0.30, 0.27, 0.26)
    g.add_color_stop_rgb(1, 0.24, 0.21, 0.20)
    ctx.set_source(g)
    ctx.paint()
    s.flush()
    return s


def _rgb(surf, fw, fh):
    surf.flush()
    a = np.frombuffer(surf.get_data(), np.uint8).reshape(fh, fw, 4)
    return grade(a[:, :, 2::-1].copy())


_VIGNETTE = {}


def grade(img):
    """One finish over every frame, so the painted room and the drawn people read as one picture (21 Dec 2026):
    a soft glow around bright things (windows, screens, lamps) and a gentle darkening towards the corners."""
    try:
        import cv2
    except Exception:
        return img
    h, w = img.shape[:2]
    small = cv2.resize(img, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
    bright = cv2.subtract(small, (175, 175, 175, 0))  # (only what is already bright glows)
    glow = cv2.GaussianBlur(bright, (0, 0), 9)
    img = cv2.add(img, cv2.resize(cv2.multiply(glow, (1.6, 1.6, 1.6, 0)), (w, h), interpolation=cv2.INTER_LINEAR))
    if (w, h) not in _VIGNETTE:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        r = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2) / np.sqrt(2)
        m = (1.0 - 0.32 * np.clip((r - 0.45) / 0.55, 0, 1) ** 1.6) * 255
        _VIGNETTE[(w, h)] = cv2.merge([m.astype(np.uint8)] * 3)
    return cv2.multiply(img, _VIGNETTE[(w, h)], scale=1 / 255)


def set_picture(kdir, sid, take=0):
    """The painted set's picture from a Kaggle output folder: the picked take, else any take of it (else None).
    The film, the trailer and the thumbnail all use this, so they show the same picture."""
    d = os.path.join(kdir, "shots")
    p = os.path.join(d, f"{sid}_{take}.png")
    if os.path.exists(p):
        return p
    alts = sorted(x for x in (os.listdir(d) if os.path.isdir(d) else []) if x.startswith(sid + "_")
                  and x.endswith(".png") and "_depth" not in x and "_cut" not in x)
    return os.path.join(d, alts[0]) if alts else None


def load_set(path):
    """A set picture as a cairo surface (kept at most 1.6x the frame wide and tall to save memory: it is stretched
    to the frame anyway, and a very tall picture kept full size could fill the machine's memory)."""
    from PIL import Image
    im = Image.open(path).convert("RGB")
    if im.width > W * 1.6 or im.height > H * 1.6:
        k = min(W * 1.6 / im.width, H * 1.6 / im.height)
        im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
    a = np.asarray(im)
    bgra = np.dstack([a[..., 2], a[..., 1], a[..., 0], np.full(a.shape[:2], 255, np.uint8)])
    buf = bytearray(bgra.tobytes())
    s = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, im.width, im.height)
    s._keep = buf
    return s


def set_info(path):
    """The set's look, measured once: where its key light is (side), the light's colour (for rims), its general
    tone (desks and chairs take a little of it, so props belong to the room)."""
    from PIL import Image
    im = Image.open(path).convert("RGB")
    im.thumbnail((160, 90))
    a = np.asarray(im).astype(np.float32) / 255
    lum = a @ np.array([0.3, 0.59, 0.11], np.float32)
    hw = a.shape[1] // 2
    side = 1 if lum[:, hw:].mean() >= lum[:, :hw].mean() else -1
    top = lum >= np.quantile(lum, 0.97)
    rim = a[top].mean(0)
    rim = tuple(float(v) for v in np.clip(rim / max(1e-3, rim.max()) * 1.0, 0, 1))
    contrast = float(np.quantile(lum, 0.97) - np.median(lum))
    tone = tuple(float(v) for v in a[a.shape[0] * 2 // 3:].reshape(-1, 3).mean(0))
    wood = np.array([0.55, 0.38, 0.25])
    desk = tuple(float(v) for v in np.clip(wood * 0.65 + np.array(tone) * 0.45, 0, 1))
    return {"side": side, "rim": rim, "rim_k": float(min(0.8, max(0.4, contrast * 1.6))), "tone": tone,
            "desk": desk}


def soft_set(path):
    """A blurred quarter-size copy of a set (made once per set: depth of field costs one cheap paint a frame)."""
    from PIL import Image, ImageFilter
    im = Image.open(path).convert("RGB")
    im = im.resize((max(8, im.width // 4), max(8, im.height // 4)), Image.BILINEAR).filter(ImageFilter.GaussianBlur(2.5))
    a = np.asarray(im)
    bgra = np.dstack([a[..., 2], a[..., 1], a[..., 0], np.full(a.shape[:2], 255, np.uint8)])
    buf = bytearray(bgra.tobytes())
    s = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, im.width, im.height)
    s._keep = buf
    return s


def rough_cues(dur, seed=0):
    """Mouth shapes when Rhubarb isn't available: open/close at a talking rhythm."""
    rnd = random.Random(seed)
    cues, t = [], 0.0
    while t < dur:
        d = rnd.uniform(0.08, 0.18)
        cues.append({"start": t, "end": min(dur, t + d), "value": rnd.choice("BCDEFBC")})
        t += d
        if rnd.random() < 0.15:
            cues.append({"start": t, "end": min(dur, t + 0.12), "value": "X"})
            t += 0.12
    return cues
