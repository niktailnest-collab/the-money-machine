"""Every week: what is working on similar channels right now, turned into notes the studio can use.

Owner, 16 Dec 2026: "check the trends, what is working on other channels, and see what is best for the channel
without deviating it too much."

- Searches YouTube (Data API, the owner's YT_* keys) for videos from the last 30 days on founder / AI-business
  stories, then ranks them by views relative to the channel's size (an "outlier" did unusually well for its size).
- The free AI reads the top ones (titles, lengths, channels) and writes data/trends.json:
  subjects worth a story, title and hook patterns, typical lengths, thumbnail notes, things to avoid.
- Used by: research.topics (trending people get priority), the script writer's spine (title/hook notes, as
  "adapt, never copy") and the thumbnail planner. The channel's own identity always wins: real AI-era founder
  journeys, character-driven animated dramatisation, facts from public sources, no advice, no clickbait lies.
- Sends the owner a 3-line summary on Telegram.

python studio/trends.py          -> refresh (skips quietly without YouTube keys)
"""
import datetime
import json
import re
import os
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import ai, notify  # noqa: E402
from studio.analytics import token  # noqa: E402

OUT = os.path.join(ROOT, "data", "trends.json")
API = "https://www.googleapis.com/youtube/v3"
QUERIES = ["indie hacker AI story", "solo founder AI startup story", "how I built an AI SaaS revenue",
           "AI business founder documentary", "bootstrapped AI app million revenue", "one person AI company"]

IDENTITY = ("Our channel, Money & Machines: long, animated, character-driven retellings of REAL people's journeys "
            "building with AI in the present era - exactly how they did it, their tools and numbers, from public "
            "sources. Dramatised and labelled as such. Never advice, never 'copy this', never misleading titles or "
            "thumbnails, never another creator's words, characters or branding.")

PROMPT = """{identity}

Below are this month's best-performing videos on similar topics (views relative to their channel's size).
Find what is working that WE could use without changing who we are. Adapt ideas, never copy titles or styles.

Return JSON:
{{"subjects": [{{"name": "...", "product": "...", "why": "..."}}],   (real people whose AI-business story is
     getting attention now and that we have not necessarily covered; only names that appear below)
  "title_patterns": ["..."],     (3-5 general patterns, e.g. "number + timeframe + outcome"; no copied titles)
  "hooks": ["..."],              (2-4 kinds of openings that seem to work)
  "length": "...",               (typical length of the top long videos)
  "thumbnails": "...",           (what the titles/channels suggest about thumbnail text; one or two sentences)
  "avoid": ["..."],              (things that clash with our identity or YouTube's rules, e.g. income-claim bait)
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
{videos}"""


def get(tok, path, **params):
    req = urllib.request.Request(f"{API}/{path}?" + urllib.parse.urlencode(params, doseq=True),
                                 headers={"Authorization": f"Bearer {tok}"})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())


def minutes(iso):
    import re
    h, m, s = (int(x or 0) for x in re.fullmatch(r"P(?:\d+D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso).groups())
    return round(h * 60 + m + s / 60, 1)


def collect(tok):
    since = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=30)).strftime(
        "%Y-%m-%dT%H:%M:%SZ")
    ids = []
    for q in QUERIES:
        try:
            r = get(tok, "search", part="id", q=q, type="video", order="viewCount", publishedAfter=since,
                    relevanceLanguage="en", maxResults=15)
            ids += [i["id"]["videoId"] for i in r.get("items", []) if i.get("id", {}).get("videoId")]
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
        subs.update({c["id"]: int(c["statistics"].get("subscriberCount") or 0) for c in r.get("items", [])})
    out = []
    for v in vids:
        views = int(v["statistics"].get("viewCount") or 0)
        sub = subs.get(v["snippet"]["channelId"], 0)
        th = v["snippet"].get("thumbnails", {})
        out.append({"id": v["id"], "channel_id": v["snippet"]["channelId"],
                    "thumb": (th.get("maxres") or th.get("high") or th.get("medium") or {}).get("url", ""),
                    "published": v["snippet"].get("publishedAt", "")[:10],
                    "title": v["snippet"]["title"], "channel": v["snippet"]["channelTitle"], "views": views,
                    "subscribers": sub, "minutes": minutes(v["contentDetails"]["duration"]),
                    "outlier": round(views / max(sub, 1000), 2)})
    return sorted(out, key=lambda x: -x["outlier"])


def refresh():
    tok = token()
    if not tok:
        print("[trends] no YouTube keys (YT_CLIENT_ID/SECRET/REFRESH_TOKEN): skipped", flush=True)
        return None
    vids = [v for v in collect(tok) if v["minutes"] >= 1.5][:30]  # Shorts tell us little about long films
    if len(vids) < 5:
        print(f"[trends] only {len(vids)} videos found: keeping last month's notes", flush=True)
        return None
    text = "\n".join(f"- {v['title']} | {v['channel']} | {v['views']} views, {v['subscribers']} subs, "
                     f"{v['minutes']} min, outlier x{v['outlier']}" for v in vids)
    try:
        last_brief = json.load(open(OUT, encoding="utf-8")).get("story_brief", "") if os.path.exists(OUT) else ""
    except ValueError:
        last_brief = ""
    r = ai.generate(PROMPT.format(identity=IDENTITY, videos=text, audience=audience(tok) or "none yet",
                                  today=datetime.date.today().isoformat(),
                                  last_brief=last_brief or "none"), want_json=True, max_tokens=3000, job="bulk")
    if not isinstance(r.get("story_brief"), str):
        r["story_brief"] = last_brief
    r["search_terms"] = [s[:90] for s in (r.get("search_terms") or []) if isinstance(s, str) and s.strip()][:6]
    names = text.lower()
    r["subjects"] = [s for s in r.get("subjects", []) if isinstance(s, dict) and s.get("name")
                     and s["name"].lower() in names][:8]  # only people who really appear in the results
    r["month"] = datetime.date.today().isoformat()[:7]
    r["top"] = vids[:10]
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
    """Short notes for one consumer: "topics", "writer" or "thumbnails" ('' when there are none)."""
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
    if kind == "brief":  # which stories to look for now (rewritten every refresh: nothing about it is fixed)
        return t.get("story_brief", "") if isinstance(t.get("story_brief"), str) else ""
    if kind == "searches":  # (an AI writing from memory puts old years in: always search for now)
        year = str(datetime.date.today().year)
        return "|".join(re.sub(r"\b20\d\d\b", year, s) for s in (t.get("search_terms") or []) if isinstance(s, str))
    return ""


if __name__ == "__main__":
    print(json.dumps(refresh(), indent=1, ensure_ascii=False)[:3000])
