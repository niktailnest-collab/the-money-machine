"""Every week (Mondays, trends.yml): what is working on similar channels right now, turned into notes the studio can use.

Owner, 16 Dec 2026: "check the trends, what is working on other channels, and see what is best for the channel
without deviating it too much."

- Searches YouTube (Data API, the owner's YT_* keys) for videos and Shorts from the last 30 days - in the channel's
  general words plus the last brief's own search terms, so the search moves with the times - keeps the ones about
  people building businesses, and ranks them by views relative to the channel's size (an "outlier").
- The free AI reads the top ones (titles, lengths, channels) and writes data/trends.json:
  subjects worth a story, title and hook patterns, typical lengths, thumbnail notes, things to avoid.
- Used by: research.topics (the brief, its search terms and trending people decide which stories are looked for),
  the script writer's spine (title/hook notes, as "adapt, never copy"), the Short writer (Shorts openings), the
  thumbnail planner, and the strategist's scout (the same search). The channel's own identity always wins: real AI-era founder
  journeys, character-driven animated dramatisation, facts from public sources, no advice, no clickbait lies.
- Sends the owner a 3-line summary on Telegram.

python studio/trends.py          -> refresh (skips quietly without YouTube keys)
"""
import datetime
import json
import re
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import ai, notify  # noqa: E402
from studio.analytics import token  # noqa: E402

OUT = os.path.join(ROOT, "data", "trends.json")
API = "https://www.googleapis.com/youtube/v3"
QUERIES = ["AI company explained", "AI rise and fall story", "how AI companies make money", "AI startup scandal explained",
           "AI founder story documentary", "AI bubble explained", "one person AI company"]  # (30 Dec 2026: until then only founders' own videos were studied)

IDENTITY = ("Our channel, Money & Machines: long, animated, character-driven retellings of REAL people's journeys "
            "building with AI in the present era - exactly how they did it, their tools and numbers, from public "
            "sources. Dramatised and labelled as such. Never advice, never 'copy this', never misleading titles or "
            "thumbnails, never another creator's words, characters or branding.")


def identity():
    from studio import strategist
    return "Our channel, " + strategist.DOCUMENTARY if strategist.story_look() else IDENTITY


PROMPT = """{identity}

Below are this month's best-performing videos on similar topics (views relative to their channel's size). "OWN STORY" = somebody tells his own success on his
own channel; we can't do that, so learn SUBJECTS, titles and openings from the others: films about something the maker isn't part of.
Our channel is new: it is only shown to people when the subject is already on their minds. Say in "story_brief" which well-known names, events and money questions those are now.
Find what is working that WE could use without changing who we are. Adapt ideas, never copy titles or styles.

Return JSON:
{{"subjects": [{{"name": "...", "product": "...", "why": "..."}}],   (people or companies strangers are watching films
     about right now, known names first; only names that appear below)
  "title_patterns": ["..."],     (3-5 general patterns, e.g. "number + timeframe + outcome"; no copied titles)
  "hooks": ["..."],              (2-4 kinds of openings that seem to work)
  "length": "...",               (typical length of the top long videos)
  "thumbnails": "...",           (what the titles/channels suggest about thumbnail text; one or two sentences)
  "avoid": ["..."],              (things that clash with our identity or YouTube's rules, e.g. income-claim bait)
  "short_hooks": ["..."],        (2-4 kinds of first-3-seconds openings and endings that work in the SHORTS below,
                                  in general terms; [] if there are no Shorts)
  "story_brief": "...",          (3-4 sentences: which kinds of people's stories are rising RIGHT NOW in these
                                  videos - who they are, the AI tools and platforms in the spotlight, the angle
                                  viewers respond to - and what seems to be fading. Read it from the videos below
                                  and from who watches us; never from old assumptions. It replaces last time's brief.)
  "search_terms": ["..."],       (4-6 web searches that would find such stories now, in today's words)
  "summary": "..."}}             (two plain sentences for the channel owner)

TODAY: {today}. Search terms are for finding stories happening now.

WHO WATCHES US (YouTube Analytics, last 90 days; empty while the channel is new):
{audience}

LAST TIME'S BRIEF (to see what changed, not to keep):
{last_brief}

VIDEOS:
{videos}

SHORTS (vertical, under 3 minutes):
{shorts}"""


class QuotaLeft(Exception):
    """Today's YouTube API units are (nearly) used up: the rest waits for tomorrow."""


def get(tok, path, **params):
    """A read from YouTube's Data API, counted in data/usage.json (studio/budget.py). Non-urgent: it is refused
    when only the upload reserve is left, and a "quota exceeded" answer marks the day as used up."""
    from studio import budget
    cost = budget.yt_cost(path)
    if not budget.allow("yt", cost):
        raise QuotaLeft(f"YouTube API units for today are kept for uploads ({budget.summary()})")
    req = urllib.request.Request(f"{API}/{path}?" + urllib.parse.urlencode(params, doseq=True),
                                 headers={"Authorization": f"Bearer {tok}"})
    try:
        out = json.loads(urllib.request.urlopen(req, timeout=60).read())
    except urllib.error.HTTPError as e:
        if e.code == 403:
            try:
                body = e.read().decode("utf-8", "replace")
            except Exception:
                body = ""
            if "quota" in body.lower():
                budget.charge("yt", max(0, budget.left("yt")), "quota exceeded")
                raise QuotaLeft("YouTube says today's API quota is used up") from None
        raise
    budget.charge("yt", cost, os.environ.get("GITHUB_WORKFLOW") or "trends")
    return out


def minutes(iso):
    import re
    h, m, s = (int(x or 0) for x in re.fullmatch(r"P(?:\d+D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso).groups())
    return round(h * 60 + m + s / 60, 1)


NICHE = re.compile(r"\bbuil[dt]|\bfounder|\bstart-?up|\bsaas\b|\brevenue|\bmrr\b|\barr\b|\bbootstrap|"
                   r"\bindie|\bsolo\b|\bbusiness|\bcompany|\bmillion|\$\s?\d|₹\s?\d|\blaunch|\bapp\b|"
                   r"\bside project|\bone[- ]person|\bentrepreneur|\bincome|\bprofit|\bcustomers?\b", re.I)


def niche(v, names=()):
    """Is this video about someone building a business (our niche), not e.g. a hacking tool explainer? The words are
    the channel's identity (people building with AI); WHO is never fixed: this week's trending names also count."""
    t = v.get("title", "")
    return bool(NICHE.search(t)) or bool(re.search(r"\bAI\b", t) and re.search(r"bubble|rise|billion|\bipo\b|valuation|scandal|collapse|money|bankrupt", t, re.I)) or any(n and n.lower() in t.lower() for n in names)


def is_short(v):
    """A YouTube Short: up to a minute, or up to 3 minutes and tagged #shorts (YouTube's limit since Oct 2024)."""
    m = v.get("minutes") or 0
    return m <= 1.05 or (m <= 3 and "#short" in (v.get("title", "") + " " + v.get("tags", "")).lower())


def queries():
    """What to search YouTube for: the channel's identity in general words, plus the latest brief's own search
    terms (rewritten every week from what's rising), so what we watch moves with the times."""
    fresh = [q for q in notes("searches").split("|") if q.strip()][:6]
    return list(dict.fromkeys(fresh + QUERIES))[:10]


def collect(tok, shorts=False):
    """Recent niche videos ranked by views relative to their channel's size. shorts=True: the niche's Shorts."""
    since = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=30)).strftime(
        "%Y-%m-%dT%H:%M:%SZ")
    ids = []
    for q in (queries()[:5] if shorts else queries()):
        try:
            extra = {"videoDuration": "short"} if shorts else {}
            r = get(tok, "search", part="id", q=q + (" #shorts" if shorts else ""), type="video", order="viewCount",
                    publishedAfter=since, relevanceLanguage="en", maxResults=15, **extra)
            ids += [i["id"]["videoId"] for i in r.get("items", []) if i.get("id", {}).get("videoId")]
        except QuotaLeft as e:
            print(f"[trends] {e}: stopping the searches here", flush=True)
            break
        except Exception as e:
            print(f"[trends] search '{q}': {type(e).__name__}", flush=True)
    ids = list(dict.fromkeys(ids))
    vids = []
    for k in range(0, len(ids), 50):
        r = get(tok, "videos", part="snippet,statistics,contentDetails", id=",".join(ids[k:k + 50]))
        vids += r.get("items", [])
    chans = {v["snippet"]["channelId"] for v in vids}
    subs = {}
    chans = list(chans)
    for k in range(0, len(chans), 50):
        r = get(tok, "channels", part="statistics", id=",".join(chans[k:k + 50]))
        subs.update({c["id"]: (None if c["statistics"].get("hiddenSubscriberCount")  # (unknown size: can't rank)
                               else int(c["statistics"].get("subscriberCount") or 0)) for c in r.get("items", [])})
    out = []
    for v in vids:
        views = int(v["statistics"].get("viewCount") or 0)
        sub = subs.get(v["snippet"]["channelId"])
        if sub is None:
            continue
        th = v["snippet"].get("thumbnails", {})
        out.append({"id": v["id"], "channel_id": v["snippet"]["channelId"],
                    "thumb": (th.get("maxres") or th.get("high") or th.get("medium") or {}).get("url", ""),
                    "published": v["snippet"].get("publishedAt", "")[:10],
                    "title": v["snippet"]["title"], "channel": v["snippet"]["channelTitle"], "views": views,
                    "tags": " ".join(v["snippet"].get("tags") or [])[:200],
                    "subscribers": sub, "minutes": minutes(v["contentDetails"]["duration"]),
                    "outlier": round(views / max(sub, 1000), 2)})
    return sorted(out, key=lambda x: -x["outlier"])


def refresh():
    tok = token()
    if not tok:
        print("[trends] no YouTube keys (YT_CLIENT_ID/SECRET/REFRESH_TOKEN): skipped", flush=True)
        return None
    names = [x.split(" (")[0] for x in notes("topics").split("; ") if x]
    got = [v for v in collect(tok) if niche(v, names)]
    vids = [v for v in got if v["minutes"] >= 1.5][:30]  # long videos: what works for films
    try:  # the niche's Shorts too (our trailer Shorts have their own script: owner, 19 Dec 2026)
        shorts = [v for v in collect(tok, shorts=True) if is_short(v) and niche(v, names)][:12]
    except Exception as e:
        shorts = []
        print(f"[trends] Shorts search: {type(e).__name__}", flush=True)
    shorts = shorts or [v for v in got if is_short(v)][:12]
    if len(vids) < 5:
        print(f"[trends] only {len(vids)} videos found: keeping last time's notes", flush=True)
        return None
    from studio.demand import OWN_VOICE
    text = "\n".join(f"- {'OWN STORY: ' if OWN_VOICE.search(v['title']) else ''}{v['title']} | {v['channel']} | {v['views']} views, {v['subscribers']} subs, "
                     f"{v['minutes']} min, outlier x{v['outlier']}" for v in vids)
    stext = "\n".join(f"- {v['title']} | {v['channel']} | {v['views']} views, {v['subscribers']} subs, "
                      f"outlier x{v['outlier']}" for v in shorts) or "none found"
    try:
        last_brief = json.load(open(OUT, encoding="utf-8")).get("story_brief", "") if os.path.exists(OUT) else ""
    except ValueError:
        last_brief = ""
    r = ai.generate(PROMPT.format(identity=identity(), videos=text, shorts=stext, audience=audience(tok) or "none yet",
                                  today=datetime.date.today().isoformat(),
                                  last_brief=last_brief or "none"), want_json=True, max_tokens=3000, job="bulk")
    if not isinstance(r, dict):
        return None
    if not isinstance(r.get("story_brief"), str) or not r["story_brief"].strip():
        r["story_brief"] = last_brief
    year = str(datetime.date.today().year)  # (an AI writing from memory puts old years in: always search for now)
    r["search_terms"] = [re.sub(r"\b20\d\d\b", year, s)[:90] for s in (r.get("search_terms") or [])
                         if isinstance(s, str) and s.strip()][:6]
    names = (text + stext).lower()
    r["short_hooks"] = [x[:200] for x in (r.get("short_hooks") or []) if isinstance(x, str) and x.strip()][:4]
    r["subjects"] = [s for s in r.get("subjects", []) if isinstance(s, dict) and s.get("name")
                     and s["name"].lower() in names][:8]  # only people who really appear in the results
    r["wide"] = True  # (made since 30 Dec 2026: from what strangers watch, not from founders' own channels)
    r["month"] = datetime.date.today().isoformat()[:7]
    r["updated"] = datetime.date.today().isoformat()
    r["top"] = vids[:10]
    r["top_shorts"] = shorts[:6]
    json.dump(r, open(OUT, "w"), indent=1, ensure_ascii=False)
    if r.get("summary"):
        notify.telegram("📈 Weekly trend check: " + r["summary"][:600])
    return r


def audience(tok):
    """Who watches us: age groups, gender and top countries from YouTube Analytics (last 90 days), in words."""
    from studio.analytics import query
    end = datetime.date.today()
    span = dict(startDate=(end - datetime.timedelta(days=90)).isoformat(), endDate=end.isoformat())
    out = []
    try:
        rows = query(tok, dimensions="ageGroup,gender", metrics="viewerPercentage", **span)
        ages = {}
        for r in rows:
            ages[r["ageGroup"]] = ages.get(r["ageGroup"], 0) + r["viewerPercentage"]
        if ages:
            out.append("ages: " + ", ".join(f"{k.replace('age', '')} {v:.0f}%" for k, v in
                                            sorted(ages.items(), key=lambda x: -x[1])[:4]))
        rows = query(tok, dimensions="country", metrics="views", sort="-views", maxResults=5, **span)
        if rows:
            out.append("top countries: " + ", ".join(f"{r['country']} {r['views']}" for r in rows))
    except Exception as e:
        print(f"[trends] audience unavailable: {type(e).__name__}", flush=True)
    return "; ".join(out)


def notes(kind):
    """Short notes for one consumer ('' when there are none): "topics" (trending people), "writer" (title and hook
    patterns for the film's spine), "short" (Shorts openings for the Short writer), "thumbnails", "brief" (which
    stories to look for now) and "searches" (the brief's web searches, in this year's words)."""
    try:
        return _notes(kind)
    except Exception as e:  # a bad trends file must never stop stories, scripts or thumbnails
        print(f"[trends] notes unavailable: {type(e).__name__}", flush=True)
        return ""


def _notes(kind):
    if not os.path.exists(OUT):
        return ""
    t = json.load(open(OUT, encoding="utf-8"))
    strs = lambda k: [x for x in (t.get(k) or []) if isinstance(x, str)]
    t.update(title_patterns=strs("title_patterns"), hooks=strs("hooks"), avoid=strs("avoid"),
             subjects=[x for x in (t.get("subjects") or []) if isinstance(x, dict) and x.get("name")])
    if not isinstance(t.get("thumbnails"), str):
        t["thumbnails"] = ""
    if kind == "topics":
        return "; ".join(f"{s['name']} ({s.get('product', '')})" for s in t.get("subjects", []))
    if kind == "writer":
        parts = t.get("title_patterns", [])[:4] + t.get("hooks", [])[:3]
        return ("What works on similar channels this month (adapt to our style, never copy): " + "; ".join(parts)
                + (". Avoid: " + "; ".join(t.get("avoid", [])[:4]) if t.get("avoid") else "")) if parts else ""
    if kind == "thumbnails":
        return t.get("thumbnails", "")
    if kind == "short":  # the Short writer (studio/short_plan.py write_story)
        sh = strs("short_hooks")[:3]
        return ("What works in similar Shorts this week (adapt to our style, never copy): " + "; ".join(sh)
                + (". Avoid: " + "; ".join(t.get("avoid", [])[:3]) if t.get("avoid") else "")) if sh else ""
    if kind == "brief":  # which stories to look for now (rewritten every refresh: nothing about it is fixed)
        return t.get("story_brief", "") if isinstance(t.get("story_brief"), str) else ""
    if kind == "searches":  # (an AI writing from memory puts old years in: always search for now)
        year = str(datetime.date.today().year)
        return "|".join(re.sub(r"\b20\d\d\b", year, s) for s in (t.get("search_terms") or []) if isinstance(s, str))
    return ""


if __name__ == "__main__":
    print(json.dumps(refresh(), indent=1, ensure_ascii=False)[:3000])
