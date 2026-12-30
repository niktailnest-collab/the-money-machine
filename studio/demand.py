"""Do strangers watch videos about this at all? Measured on YouTube before the studio spends days on a story.

30 Dec 2026, owner: "the views is too bad". Measured that day: four films shown 2 to 38 times each. The same story as our Base44 film had 10 views on
another young channel; a channel started on 16 October had 14,800 subscribers after 23 videos. The difference was the subject: things everybody has
already heard of (the AI bubble, Nvidia, Anthropic), not founders nobody searches for. Until then the studio was even told to "skip big companies".

measure(name, product)  -> {"wanted": 0-10, "third": views of the third best video by strangers, "small": best by a channel under 50,000 subscribers, "videos": [...]}
rising()                -> what broke out on small channels in the last weeks: titles with their numbers, where new stories are looked for
asked(words)            -> what people type into YouTube's search box after these words (for titles, descriptions and tags)
A search costs 100 of the day's 10,000 free units; without keys or units there is no measurement and nobody is judged by it.
"""
import datetime
import json
import math
import os
import re
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

LEAST = 4.0        # under this a story is never made into a film by itself: about 7,000 views for the third best video by strangers
SMALL = 50_000     # subscribers: a channel like ours could have had these views
OWN_VOICE = re.compile(r"^(how )?(i|we|my|i'm|i've)\b|\b(my|i) (built|made|quit|make|copied)\b", re.I)  # (their own story on their own channel is no proof that ours would be watched)
# Wide on purpose: whatever moves people about AI and money. The weekly brief adds its own words (studio/trends.py).
WIDE = ["AI company explained", "AI rise and fall story", "AI startup scandal", "how AI company makes money", "AI company bankrupt", "AI bubble money explained"]
DRAMA = re.compile(r"\b(love|romance|married|wife|bride|episode|ep\.?\s?\d|drama|boyfriend|undercover)\b", re.I)  # (made-up series about "billionaire CEOs")
BUSINESS = re.compile(r"\b(AI|start-?ups?|founders?|CEO|company|app|software|billions?|millions?|business)\b", re.I)


def squash(s):
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


def about(title, name, product, text=None):
    """Does this title speak of our subject? The product by its name, or the person by the full name or a surname that is no common word.
    text: title and description. A product called like an everyday thing ("Ghost") only counts next to business words or the person."""
    t, words = squash(title), {squash(w) for w in str(title).split()}
    keys = [squash(p) for p in re.split(r"[/(),|]| and ", str(product or "")) if len(squash(p)) >= 3]
    if any((k in t if len(k) >= 6 else k in words) for k in keys):
        if text is None or BUSINESS.search(text) and (squash(str(name).split()[-1] if str(name).split() else "") in squash(text) or re.search(r"\bAI\b|start-?up|founder", text)):
            return True
    for n in re.split(r"[/,&]| and ", str(name or "")):
        last = n.split()[-1] if n.split() else ""
        if squash(n) and squash(n) in t or (len(last) >= 6 and squash(last) in words):
            return True
    return False


def mark(third, small):
    """300 views = 0, a million = 10 (each step of ten times counts the same); a small channel that got through is worth a point.
    A subject where only giants are watched is worth 7 at most: we are small (about 30 small films on "how AI companies make money" got a median of 40 views)."""
    m = (math.log10(max(third, 1)) - 2.5) * 10 / 3.5 if third else 0
    return round(min(10.0 if small >= 3_000 else 7.0, max(0.0, m + (1 if small >= 20_000 else 0))), 1)


def _videos(q, days, n=25, **more):
    from studio import trends
    from studio.analytics import token
    tok = token()
    if not tok:
        return None
    since = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    r = trends.get(tok, "search", part="id", q=q, type="video", order="viewCount", publishedAfter=since, relevanceLanguage="en", maxResults=n, **more)
    ids = [i["id"]["videoId"] for i in r.get("items", []) if i.get("id", {}).get("videoId")]
    if not ids:
        return []
    vids = trends.get(tok, "videos", part="snippet,statistics,contentDetails", id=",".join(ids)).get("items", [])
    ch = trends.get(tok, "channels", part="statistics", id=",".join(sorted({v["snippet"]["channelId"] for v in vids})[:50])).get("items", [])
    subs = {c["id"]: int(c["statistics"].get("subscriberCount") or 0) for c in ch}
    return [dict(title=v["snippet"]["title"], text=v["snippet"]["title"] + " " + v["snippet"].get("description", "")[:700], channel=v["snippet"]["channelTitle"], views=int(v["statistics"].get("viewCount") or 0), subscribers=subs.get(v["snippet"]["channelId"], 0),
                 minutes=trends.minutes(v["contentDetails"]["duration"]), published=v["snippet"].get("publishedAt", "")[:10], url="https://www.youtube.com/watch?v=" + v["id"]) for v in vids]


def strangers(vids, name, product):
    """Videos about the subject that somebody else made."""
    return sorted([v for v in vids if about(v["title"], name, product, v.get("text")) and not about(v["channel"], name, product) and not OWN_VOICE.search(v["title"]) and v["minutes"] >= 3],
                  key=lambda v: -v["views"])


def measure(name, product, days=150):
    first = re.split(r"[/(),|]", str(product or ""))[0].strip()
    who = re.split(r"[/,&]| and ", str(name or ""))[0].strip()
    vids = _videos(" ".join(x for x in (first, who.split()[-1] if who and first else who) if x), days)
    if vids is None:
        return None
    got = strangers(vids, name, product)
    if len(got) < 3 and first:  # (the two names together found little: the product alone)
        more = _videos(first + " story", days) or []
        got = strangers(list({v["url"]: v for v in vids + more}.values()), name, product)
    third = got[2]["views"] if len(got) > 2 else 0
    small = max([v["views"] for v in got if v["subscribers"] < SMALL], default=0)
    return dict(wanted=mark(third, small), third=third, small=small, videos=[{k: v[k] for k in ("title", "channel", "views", "subscribers", "url")} for v in got[:5]])


def rising(days=45, least=20_000):
    """What broke out lately on channels that aren't big: the clearest sign of what a young channel can be watched for."""
    from studio import trends
    qs = list(dict.fromkeys([q for q in trends.notes("searches").split("|") if q.strip()][:2] + WIDE))
    out = {}
    for q in qs[:8]:
        try:
            for v in _videos(q, days, videoDuration="medium") or []:
                if v["views"] >= least and v["subscribers"] and v["views"] >= .5 * v["subscribers"] and not OWN_VOICE.search(v["title"]) and not DRAMA.search(v["title"]) and BUSINESS.search(v["title"]) and v["title"].isprintable() and re.search(r"[a-z]{3}", v["title"]):
                    out[v["url"]] = dict(v, times=round(v["views"] / max(v["subscribers"], 1000), 1))
        except Exception as e:  # noqa: BLE001 (a help, never a hurdle)
            print(f"[demand] '{q}': {type(e).__name__} {str(e)[:100]}", flush=True)
            if "Quota" in type(e).__name__:
                break
    return sorted(out.values(), key=lambda v: (v["subscribers"] >= SMALL, -v["times"]))[:30]


def asked(words, n=10):
    try:
        u = "https://suggestqueries.google.com/complete/search?" + urllib.parse.urlencode(dict(client="firefox", ds="yt", hl="en", q=words))
        r = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=20).read().decode("utf-8", "replace"))
        return [s for s in r[1] if isinstance(s, str)][:n]
    except Exception as e:  # noqa: BLE001
        print(f"[demand] search box: {type(e).__name__}", flush=True)
        return []


if __name__ == "__main__":
    for a in sys.argv[1:]:
        n, _, p = a.partition("|")
        d = measure(n.strip(), p.strip())
        print(json.dumps(dict(story=a, **(d or {})), ensure_ascii=False)[:1500], flush=True)
        print("   typed:", asked(p.strip() or n.strip()), flush=True)
