"""The picture list of a Short and the thumbnails: every picture painted for this one story, by an art director who has read the finished words.

python studio/board.py <slug>   ->  episodes/<slug>/board.json {"style", "short": {line id: [{"on", "see", "big", "turn"}]}, "thumbs": [{"words", "see", "side", "face"}]}

30 Dec 2026, owner: "the shorts should be op", thumbnails "not in template". Until then a Short was words on coloured grounds, the spoken line written out twice, about one new
picture in four seconds; and two of three thumbnails were the same little blue figures, whatever the film was about.
Now studio/doc_plan.py orders these pictures from the free graphics computer and reel/ cuts them to the voice: a new picture about every two seconds, big words that follow the voice.
Without a list, or without the painted pictures, everything is made as before.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import ai, doc as D  # noqa: E402

PER = 5.2           # spoken words per picture: about two seconds
MOST = 26           # pictures for one Short (about 25 minutes of the free graphics computer)
END = " No text, no letters, no numbers, no logos, no watermark."
SIDES = ("left", "right", "top")
FACES = ("outline", "slab")
WRITTEN = re.compile(r"\b(sign|label|headline|caption|text|word|letters?|logo|title)\b[^.]{0,30}\b(says?|reads?|saying|reading|written|with the words)\b|[\"“][^\"”]{2,}[\"”]", re.I)


def path(slug):
    return os.path.join(ROOT, "episodes", slug, "board.json")


def load(slug):
    try:
        return json.load(open(path(slug), encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def norm(w):
    return re.sub(r"[^a-z0-9]", "", str(w).lower())


def styles(slug, n=4):
    """How the last videos were painted: the next one looks different."""
    d, out = os.path.join(ROOT, "episodes"), []
    for s in os.listdir(d) if os.path.isdir(d) else []:
        if s != slug and os.path.exists(os.path.join(d, s, "board.json")):
            out.append((os.path.getmtime(os.path.join(d, s, "board.json")), str(load(s).get("style") or "")[:220]))
    return [x for _, x in sorted(out)[-n:] if x]


def starts_at(on, say):
    """Do these words stand in the line? Their place, or None."""
    w, q = [norm(x) for x in say.split()], [norm(x) for x in str(on or "").split() if norm(x)]
    return next((i for i in range(len(w)) if q and w[i:i + len(q)] == q), None)


def check(b, doc):
    """What is wrong with a picture list, in plain words. Small slips are put right here."""
    bad, ls = [], doc["short"]["lines"]
    names = [norm(x) for x in str(doc.get("name", "")).split() if len(norm(x)) > 3]

    def see(p, where):
        t = str(p.get("see") or "").strip()
        if len(t.split()) < 12:
            bad.append(f"{where}: describe the picture fully (subject, action, distance, light), at least 12 words")
        if WRITTEN.search(t):
            bad.append(f"{where}: no written words inside a picture, they come out garbled")
        if any(n in {norm(x) for x in t.split()} for n in names) or (" " in str(doc.get("name", "")).strip() and norm(doc["name"]) in norm(t)):
            bad.append(f"{where}: never the real person: show what stands for them (hands, an empty chair, a coat, a silhouette)")
        p["see"] = t
    if len(str(b.get("style") or "").split()) < 8:
        bad.append("style: one full sentence that every picture shares")
    short, n = b.get("short") if isinstance(b.get("short"), dict) else {}, 0
    for x in ls:
        ps = [p for p in (short.get(x["id"]) or []) if isinstance(p, dict)]
        keep, last = [], -1
        for k, p in enumerate(ps):
            i = 0 if not keep else starts_at(p.get("on"), x["say"])
            if i is None or (keep and i <= last):
                continue  # (its words don't stand in the line: the picture before stays a little longer)
            last = i
            see(p, f"{x['id']} picture {k + 1}")
            big = str(p.get("big") or "").strip()
            if big and (len(big.split()) > 3 or not D.numbers(big) or not D.numbers(big) <= {v for y in ls[:ls.index(x) + 1] for v in D.numbers(y["say"])}):
                big = ""  # (only a figure that is spoken)
            keep.append(dict(on=p.get("on") if keep else "", see=p["see"], big=big, turn=bool(p.get("turn"))))
        if not keep:
            bad.append(f"{x['id']}: no picture")
        short[x["id"]] = keep
        n += len(keep)
    want = sum(len(x["say"].split()) for x in ls) / PER
    if n < .6 * want:
        bad.append(f"only {n} pictures: the Short needs about {want:.0f}, a new one every two seconds")
    if n > MOST:
        bad.append(f"{n} pictures: at most {MOST}")
    b["short"] = short
    th = []
    for k, t in enumerate(b.get("thumbs") or [], 1):
        if not isinstance(t, dict):
            continue
        w = str(t.get("words") or "").upper().strip(" |")
        if not 1 <= len(w.replace("|", " ").split()) <= 4 or len(w.split("|")) > 2:
            bad.append(f"thumbnail {k}: 1 to 4 words in one or two rows")
            continue
        if not D.numbers(w) <= {v for x in D.lines(doc) or ls for v in D.numbers(x["say"])}:
            bad.append(f"thumbnail {k}: the figure in \"{w}\" isn't said in the film")
            continue
        see(t, f"thumbnail {k}")
        th.append(dict(words=w, see=t["see"], side=t.get("side") if t.get("side") in SIDES else "left", face=t.get("face") if t.get("face") in FACES else "outline", why=str(t.get("why") or "")[:160]))
    if not D.is_short(doc) and len(th) < 3:
        bad.append("three thumbnails are needed")
    b["thumbs"] = th
    return bad


def ask(doc, trouble="", last=None):
    ls, film = doc["short"]["lines"], not D.is_short(doc)
    want = max(6, min(MOST, round(sum(len(x["say"].split()) for x in ls) / PER)))
    return f"""You are the art director of a young YouTube channel about AI and money. People scroll past in a second. You decide what is SEEN; an AI painter makes each picture from your words alone.

THE VIDEO: {doc['title']}   (about {doc['name']}, {doc['product']})
{('WHAT IT TELLS: ' + ' '.join(x['say'] for x in D.lines(doc))[:3500]) if film else ''}

1. "style": one sentence that EVERY picture of this video shares: the medium, the light, the colours. Take it from this story: what would its world look like as a photograph, a miniature set, a painted poster, a paper scene, a clay model, a film still? Bright and rich enough to stop a thumb; never dim grey offices.
{('The last videos looked like this, choose something clearly different: ' + json.dumps(styles(doc['slug']), ensure_ascii=False)) if styles(doc['slug']) else ''}

2. "short": THE SHORT, spoken line by line. About {want} pictures in all: a new one every two seconds. For each line a list of pictures; the first starts with the line, each further one has "on": two or three EXACT words of the line at which it comes in.
{chr(10).join(f"{x['id']}: {x['say']}" for x in ls)}
- The FIRST picture must stop somebody who sees it without sound: the strangest, clearest thing in this story, large and close.
- Every picture shows ONE thing happening that makes the words visible, so that a person without sound understands: an idea becomes an object ("the bill grows" = a till receipt spilling down a staircase). Never somebody just sitting at a laptop, never a handshake, never a glowing brain, robot or circuit board.
- Change the distance every time: very close, wide, from above, over a shoulder. Follow one object or place through the Short, so that it feels like one small film, and let the last picture answer the first.
- "big": only when a figure is spoken at that moment: that figure, short ("$80M"). "turn": true for the one picture where the story turns.

{'''3. "thumbs": THREE clearly different thumbnails for the film, seen at the size of a stamp next to twenty others.
- "words": 1 to 4 words, "|" between two rows. A stranger must see at once WHAT it is about: the name or thing everybody knows, or the figure that shocks. Not the title again.
- "see": one single scene that shows the conflict: one large subject filling half the picture, one clear feeling (alarm, greed, pride, loss), one object that tells the story, strong light against a plain, darker or brighter ground. Leave the side for the words empty and calm.
- "side": where the words go: left, right or top. "face": "outline" (big white letters with a dark edge) or "slab" (letters on a block of colour).
- Three different ideas: one with a face or figure showing a strong feeling, one with a striking object, one contrast (before and after, small against huge).''' if film else ''}

EACH "see": 25 to 60 words of plain description: the subject, what it does, where, how near the camera is, the light. No written words, screens with text, logos or brand signs in it. People are nobody in particular: never the real person, never a celebrity; show what stands for them.
{('YOUR LAST LIST: ' + json.dumps(last, ensure_ascii=False)[:9000] + chr(10) + 'PUT THIS RIGHT and return the whole list again: ' + '; '.join(trouble[:10])) if trouble else ''}
Return JSON: {{"style":"...","short":{{"{ls[0]['id']}":[{{"see":"...","big":"","turn":false}},{{"on":"exact words","see":"...","big":"","turn":false}}]}}{', "thumbs":[{"words":"...","see":"...","side":"left","face":"outline","why":"..."}]' if film else ''}}}"""


def make(slug, notes="", parts=("short", "thumb")):
    doc, was = D.load(slug), load(slug)
    said = D.key([x["say"] for x in doc["short"]["lines"]])
    b, bad = {}, []
    for k in range(3):
        q = ask(doc, bad, b) + (f"\nTHE OWNER ASKS: {notes}" if notes else "")
        try:
            b = ai.generate(q, want_json=True, strong=k == 0, max_tokens=30000, temperature=.8)
        except ai.AIUnavailable:  # (the good ones are used up today: one with a bigger allowance does it, better than no pictures)
            if k:
                raise
            b = ai.generate(q, want_json=True, max_tokens=30000, temperature=.8)
        b = b if isinstance(b, dict) else {}
        bad = check(b, doc)
        print(f"[board] try {k + 1} ({ai.last_model}): {sum(len(v) for v in b['short'].values())} pictures, {len(b['thumbs'])} thumbnails; to put right: {bad[:4]}", flush=True)
        if not bad:
            break
    b = dict(style=str(b.get("style") or ""), said=said, title=doc["title"], short=b["short"], thumbs=[dict(t, style=str(b.get("style") or "")) for t in b["thumbs"]], left=bad)
    if was.get("said") == said and "short" not in parts:  # (he only wants other thumbnails: the Short's painted pictures stay)
        b.update(style=was["style"], short=was["short"])
    if was.get("thumbs") and "thumb" not in parts:
        b["thumbs"] = was["thumbs"]
    if not b["style"] or not any(b["short"].values()):
        raise SystemExit("[board] no usable picture list")
    json.dump(b, open(path(slug), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    if len(b["thumbs"]) >= 2:  # (the same words everywhere: on the picture, on the review page, in the choice)
        doc["thumbs"] = [dict(words=t["words"], show=dict(do="desk"), why=t["why"]) for t in b["thumbs"][:3]]
        D.save(slug, "doc.json", doc)
        D.save(slug, "storyboard.json", D.storyboard(doc))
    return b


def job(see, style, tall, **more):
    p = f"{see.rstrip('. ')}. {style.rstrip('. ')}." + (" Upright picture, the main thing in the upper two thirds, the lowest third calm." if tall else "") + END
    j = dict(type="scene", prompt=p, tall=tall, motion="", seed=0)
    return dict(j, id="s" + D.key({k: j[k] for k in ("prompt", "tall", "seed")}), what=see, who="as described", close=True, **more)


def jobs(slug, doc):
    """The pictures to paint: [job]. Empty when the list belongs to other words than the ones spoken now."""
    b = load(slug)
    out = []
    if b.get("said") == D.key([x["say"] for x in doc["short"]["lines"]]):
        out += [job(p["see"], b["style"], True) for x in doc["short"]["lines"] for p in b["short"].get(x["id"], []) if len(p["see"].split()) >= 6][:MOST]
    if not D.is_short(doc):
        out += [job(t["see"], t.get("style") or b["style"], False, thumb=k) for k, t in enumerate(b.get("thumbs") or [], 1) if len(t["see"].split()) >= 6]
    return out


MOVES = [([1.02, 1.17], "50% 38%"), ([1.2, 1.04], "50% 45%"), ([1.06, 1.2], "30% 40%"), ([1.18, 1.05], "70% 42%"), ([1.03, 1.14], "50% 60%")]


def short_plan(slug, doc, pics_dir):
    """The Short's shots from the painted pictures, for reel/: {line id: [shot]}, or None when too few pictures were made."""
    b = load(slug)
    ls = doc["short"]["lines"]
    if b.get("said") != D.key([x["say"] for x in ls]):
        return None
    plan, have, n = {}, 0, 0
    for x in ls:
        shots = []
        for p in b["short"].get(x["id"], []):
            n += 1
            i = job(p["see"], b["style"], True)["id"]
            if not os.path.exists(os.path.join(pics_dir or "", "scenes", i + ".png")):
                continue
            z, o = MOVES[have % len(MOVES)]
            s = dict(do="clip", a=dict(still=i, z=z, origin=o, pure=1, **({"big": p["big"]} if p.get("big") else {}), **({"hit": 1} if p.get("turn") else {})), mode="dark", enter="zoom" if p.get("turn") else "cut")
            if shots or p.get("on"):
                s["on"] = p["on"]
            shots.append(s)
            have += 1
        if shots and not b["short"][x["id"]][0].get("on") and "on" in shots[0]:  # (the line's first picture is missing: the next one takes its place)
            shots[0].pop("on")
        plan[x["id"]] = shots
    if not n or have < .7 * n or not plan[ls[0]["id"]]:
        return None
    return plan


if __name__ == "__main__":
    make(sys.argv[1])
