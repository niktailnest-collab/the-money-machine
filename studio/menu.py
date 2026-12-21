"""The owner's Telegram menu (owner, 17 Dec 2026: "remembering the commands is too much - just give me options").

/start (or /menu) shows buttons; each button answers in plain words from the studio's own files. The studio still
sends its own updates; this is for when the owner wants to know something now.
"""
import datetime
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

BUTTONS = [  # (key, label) - two per row
    ("progress", "📊 Progress"), ("next", "⏰ Next film"),
    ("health", "🩺 Channel health"), ("plans", "🧭 Plans"),
    ("results", "📈 Latest results"), ("learned", "📚 What it learned"),
    ("ideas", "💡 Next story ideas"), ("shorts", "🎬 Shorts"),
    ("suggest", "✍️ Suggest a person"), ("pause", "⏯️ Pause / Resume"),
]


def keyboard(site):
    rows = [[{"text": BUTTONS[i][1], "callback_data": f"m:{BUTTONS[i][0]}"},
             {"text": BUTTONS[i + 1][1], "callback_data": f"m:{BUTTONS[i + 1][0]}"}] for i in range(0, len(BUTTONS), 2)]
    rows.append([{"text": "🌐 Open the review site", "url": site}])
    return {"inline_keyboard": rows}


def _load(name, default):
    try:
        return json.load(open(os.path.join(ROOT, "data", name), encoding="utf-8"))
    except Exception:
        return default


def health(st):
    h = _load("health.json", {})
    out = ["🩺 Channel health"]
    out.append("• Studio: " + ("⏸️ paused (tap Pause / Resume to start again)" if st.get("paused") else "running"))
    if h:
        out.append(f"• Weekly check ({h.get('date')}): " + ("all keys and services OK" if not h.get("problems") else
                                                          "needs a person: " + "; ".join(h["problems"])[:500]))
    stuck = [v.get("title") or s for s, v in st["videos"].items() if v.get("step") == "waiting_retry"]
    if stuck:
        out.append(f"• Retrying by itself: {', '.join(stuck)[:200]}")
    q = _load("kaggle_quota.json", {})
    if q.get("at", "") >= (datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) - datetime.timedelta(days=7)).isoformat():
        out.append("• Kaggle's free GPU hours ran out this week (films continue when they refill)")
    dl = _load("doctor_log.json", {"visits": []})["visits"]
    week = (datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) - datetime.timedelta(days=7)).isoformat()
    fixes = [x for x in dl if x["at"] >= week and x.get("commit")]
    out.append(f"• Self-repair this week: {len(fixes)} fix(es)" + (": " + "; ".join(x.get("diagnosis", "")[:80]
                                                                                   for x in fixes[-2:]) if fixes else ""))
    led = _load("videos.json", {"videos": []})
    pub = [v for v in led["videos"] if v.get("youtube_id")]
    out.append(f"• On YouTube: {sum(1 for v in pub if v.get('kind', 'long') == 'long')} film(s), "
               f"{sum(1 for v in pub if v.get('kind') == 'short')} Short(s)")
    pol = os.path.join(ROOT, "data", "policies")
    if os.path.isdir(pol) and os.listdir(pol):
        last = max(os.path.getmtime(os.path.join(pol, f)) for f in os.listdir(pol))
        out.append(f"• YouTube rules: checked weekly (watching {len(os.listdir(pol))} rule pages)")
    return "\n".join(out)


def plans(st):
    pb = _load("playbook.json", {"rules": []})
    rules = [r for r in pb.get("rules", []) if r.get("status") in ("trial", "kept")][-6:]
    out = ["🧭 What the studio is planning"]
    if rules:
        out.append("Trying in the next films:")
        out += [f"• {'✅ kept' if r['status'] == 'kept' else '🧪 testing'} ({r['area']}): {r['rule'][:200]}"
                for r in rules]
    nb = pb.get("needs_build") or []
    if nb:  # learned ideas the engine couldn't do yet: the builder makes them (studio/builder.py)
        icon = {"open": "🛠 being built", "built": "✅ built", "parked": "⏸ couldn't build safely yet",
                "needs_key": "🔑 needs a free key from you"}
        out.append("\nNew features the studio is building for itself:")
        out += [f"• {icon.get(x.get('state', 'open'), '🛠')}: {x.get('idea', '')[:140]}"
                + (f"\n   {x['note'][:160]}" if x.get("note") else "") for x in nb[-4:]]
    memo = (pb.get("memos") or [{}])[-1].get("memo")
    if memo:
        out.append(f"\nLatest strategy note: {memo[:700]}")
    t = _load("trends.json", {})
    if t.get("summary"):
        out.append(f"\nThis week's trend check: {t['summary'][:400]}")
    return "\n".join(out) if len(out) > 1 else "🧭 No plans written yet: the strategist studies the niche every Saturday."


def results(st):
    led = _load("videos.json", {"videos": []})
    pub = [v for v in led["videos"] if v.get("youtube_id")][-6:]
    if not pub:
        return "📈 Nothing published yet: results show here after the first film is on YouTube (they update weekly)."
    out = ["📈 Latest results (updated weekly)"]
    for v in reversed(pub):
        r = v.get("results") or {}
        bits = [f"{r['views']} views" if r.get("views") is not None else "no numbers yet"]
        if r.get("avg_view_pct") is not None:
            bits.append(f"watched {r['avg_view_pct']:.0f}% on average")
        if r.get("ctr"):  # (already a percent: studio/reach.py window - a 0.8% week must not show as 80%)
            bits.append(f"{float(r['ctr']):.1f}% clicked the thumbnail")
        out.append(f"• {('🎬 ' if v.get('kind', 'long') == 'long' else '📱 ')}{(v.get('title') or v['slug'])[:60]}: "
                   + ", ".join(bits))
    return "\n".join(out)


def learned(st):
    led = _load("videos.json", {"videos": [], "lessons": []})
    pb = _load("playbook.json", {"rules": []})
    out = ["📚 What the studio has learned"]
    for l in (led.get("lessons") or [])[-4:]:
        out.append(f"• From your own videos: {str(l)[:200]}")
    kept = [r for r in pb.get("rules", []) if r.get("status") == "kept"][-3:]
    dropped = [r for r in pb.get("rules", []) if r.get("status") == "dropped"][-2:]
    out += [f"• Works for us (kept): {r['rule'][:160]}" for r in kept]
    out += [f"• Didn't help (dropped): {r['rule'][:120]}" for r in dropped]
    th = _load("thumb_lessons.json", [])
    if isinstance(th, list) and th:
        out.append(f"• Thumbnails: {str(th[-1])[:200]}")
    if len(out) == 1:
        out.append("• Nothing yet: learning starts once videos are published and have a week of numbers.")
    return "\n".join(out)


def ideas(st):
    t = _load("topics.json", {"topics": []})
    tr = _load("trends.json", {})
    tried = {(v.get("name") or "").lower() for v in st["videos"].values()}
    out = ["💡 Next story ideas"]
    for x in [x for x in t.get("topics", []) if x.get("name", "").lower() not in tried][:5]:
        out.append(f"• {x['name']} - {x.get('product', '')}: {x.get('why', x.get('angle', ''))[:120]}")
    for s in [s for s in tr.get("subjects", []) if s.get("name", "").lower() not in tried][:3]:
        out.append(f"• (trending) {s['name']} - {s.get('product', '')}: {s.get('why', '')[:120]}")
    if len(out) == 1:
        out.append("• The list is refreshed when the next film is due. Tap ✍️ Suggest a person to add your own.")
    else:
        out.append("\nTo choose one yourself, tap ✍️ Suggest a person.")
    return "\n".join(out)


def next_film(st, now_lines):
    """⏰ Your next film: where it is, when it should reach the owner, and when it would go public."""
    out = ["⏰ Your next film"] + (now_lines or ["• Being prepared; the daily update has times."])
    led = _load("videos.json", {"videos": []})
    films = [v for v in led.get("videos", []) if v.get("kind", "long") == "long" and v.get("youtube_id")]
    if films:
        last = max(str(v.get("publish_at") or v.get("published", ""))[:10] for v in films)
        try:
            from studio.upload import FILM_GAP_DAYS
            nxt = max(datetime.date.fromisoformat(last) + datetime.timedelta(days=FILM_GAP_DAYS), datetime.date.today())
            out.append(f"• It goes public as soon as you approve it (earliest {nxt:%a %d %b}: two films are kept "
                       f"{FILM_GAP_DAYS} days apart so a film and a Short never go up the same day). Its Short "
                       "follows a day later.")
        except Exception:
            pass
    return "\n".join(out)


def shorts(st):
    try:
        from studio import shorts_queue
        items = shorts_queue.load()["items"]
    except Exception:
        items = []
    month = datetime.date.today().isoformat()[:7]
    posted = [i for i in items if i.get("status") == "uploaded" and str(i.get("uploaded", "")).startswith(month)]
    # (19 Dec 2026: trailer Shorts are uploaded with their film, not through the queue, and were never counted)
    led = _load("videos.json", {"videos": []})
    queued = {i.get("id") for i in items}  # (Shorts from the calendar are in the ledger too: never counted twice)
    trailers = [v for v in led.get("videos", []) if v.get("kind") == "short" and v.get("youtube_id")
                and v.get("slug") not in queued
                and str(v.get("publish_at") or v.get("published", "")).startswith(month)]
    posted = posted + trailers
    waiting = [i for i in items if i.get("status") in ("queued", "uploading")]
    out = ["🎬 Shorts", f"• Posted this month: {len(posted)}"]
    for v in trailers[-3:]:
        out.append(f"   - {v.get('title', '')[:70]}: youtu.be/{v['youtube_id']}")
    if waiting:
        out.append(f"• Next: {waiting[0].get('title', '')[:80]} ({len(waiting)} waiting)")
    else:
        out.append("• None waiting. Each film brings one Short with its own script, made for people who never saw "
                   "the film; it goes public a day after the film.")
    return "\n".join(out)
