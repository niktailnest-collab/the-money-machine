"""Stage 3 research: find story candidates, then build a verified fact ledger for the chosen one.

python studio/research.py topics                 -> data/topics.json (candidates with sources; owner picks one)
python studio/research.py dossier "<name>" "<product>" <slug> [deepen]
                                                 -> episodes/<slug>/research.json (verified facts, process sheets
                                                    per phase, and "gaps": what the film would still be missing)

Fact rule: the AI must copy an exact quote from a page we actually downloaded for every claim. A claim is kept only
if that quote really appears on that page. Numbers that come from the person themselves are marked self-reported.
Each source is rated primary / reputable / aggregator; a claim is "strong" when its source is primary or reputable,
or another site reports the same number. The writer may only put numbers on screen from strong claims.
"""
import datetime
import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import demand, ai, search, variety  # noqa: E402
from urllib.parse import urlparse  # noqa: E402


def norm(s):
    s = s.lower().replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').replace("–", "-")
    return re.sub(r"[^a-z0-9$%.,' ]+", " ", re.sub(r"\s+", " ", s)).strip()


# Words that say what kind of thing a product is, not which one. The story search labels products loosely ("AI-Agent Driven Org
# (Slack AI Workforce)", "DataFast & AI-Powered Micro-Apps"); demanding that whole label on a page threw every page away and
# good stories were rejected with no facts at all (found 25 Dec 2026).
GENERIC = set("""a an and the of for with by to in on my his her their your ai agent agents agentic driven powered based native org
organization company business startup startups app apps micro tool tools software saas platform product products service services
workforce team teams automation automated workflow workflows system systems studio agency personal custom clone news aggregator slack
scaling playbook exit brand folder online digital smart new solo indie project projects portfolio model builder""".split())


def labels(label):
    """The real names inside a loose label: "DataFast & AI-Powered Micro-Apps" -> ["DataFast"]; [] if it names nothing."""
    out = []
    for part in re.split(r"[()/&,;|+]|\band\b|\bby\b", label or ""):
        part = part.strip(" -\"'")
        w = re.findall(r"[a-z0-9]+", part.lower())
        if len(squash(part)) >= 3 and any(x not in GENERIC for x in w):
            out.append(part)
    return list(dict.fromkeys(out))


def person_names(name):
    """"Henry (Henry SaaS)" -> ["Henry SaaS"]: only names of two words or more, a first name alone is nobody."""
    parts = [p.strip() for p in re.split(r"[()/,;|]", name or "") if p.strip()]
    return [p for p in parts if len(p.split()) > 1] or [(name or "").strip()]


def names_person(text, name):
    """The person stands in this text: the full name, or a surname long enough not to hide in other words ("Lou" is
    in every "cloud", which let a computer-repair firm called DataFast into Marc Lou's story, 25 Dec 2026)."""
    for n in person_names(name):
        last = n.split()[-1]
        if squash(n) in squash(text) or (len(last) >= 5 and re.search(rf"\b{re.escape(last)}\b", text, re.I)):
            return True
    return False


def really_theirs(root, name):
    """A site with the product's name may be another company's. It is theirs when the address carries the person's
    name or the site itself names the person."""
    if any(squash(n) in squash(urlparse(root).netloc) for n in person_names(name)):
        return True
    for u in (root, root + "/about", root + "/blog"):
        if names_person(search.read(u), name) or any(names_person(f"{a} {x}".replace("-", " "), name) for x, a in search.links(u)):
            return True
    return False


def is_about(text, name, product):
    """The page names the product, or - when the label names no product - the person in full, in a business story."""
    body, real = squash(text[:60000]), labels(product)
    if any(squash(p) in body for p in real):
        return True
    return not real and any(squash(n) in body for n in person_names(name)) and \
        bool(re.search(r"\bAI\b|\bagents?\b|\bSaaS\b|\bstartup", text))


NEWS_SEARCHES = ["AI company news this week revenue", "AI startup collapse", "AI company valuation record founder", "most used AI app company story"]
FALLBACK_SEARCHES = ["solo founder AI app revenue interview", "AI startup bootstrapped founder story",
                     "built an AI product revenue interview", "AI business founder how we built it"]
FALLBACK_HN = ["AI revenue solo", "Show HN AI made", "my AI SaaS MRR"]


KNOWN = 6.0
WEIGHTS = dict(evidence=3, how=1, arc=2, money=2, fresh=1, curiosity=2, wanted=5)  # (wanted is measured on YouTube, never guessed: studio/demand.py)
PASS_MARK = 5.5


def compare(tl, items):
    """The stories side by side (docs/skills/CHOOSE_THE_STORY.md): the AI gives marks with reasons, the sums and the evidence count
    are ours. Best first; what stays under PASS_MARK is kept with its mark but never started by itself."""
    from studio.audit import guide
    if not tl:
        return tl
    for t in tl:  # who else writes about this person? (independent pages, content farms don't count)
        try:
            more = search.search(f"{t['name']} {t.get('product', '')} interview revenue", 8)
        except Exception:  # noqa: BLE001
            more = []
        hits = [m for m in more + items if any(squash(p) in squash(f"{m['title']} {m.get('snippet', '')}") for p in person_names(t["name"]))
                and not FARMS.search(m["url"])]
        talk = spoken_interviews(person_names(t["name"])[0], (labels(t.get("product", "")) or [""])[0], t.get("product", ""))
        hits += [dict(title=f"LONG INTERVIEW, can be heard: {e['title']}, {e['minutes']} min, {e['date']}", url=e["url"], snippet=e["about"]) for e in talk[:3]]
        t["talks"] = len(talk)
        try:
            t["demand"] = demand.measure(t["name"], t.get("product", ""))
        except Exception as e:  # noqa: BLE001 (no units left today: nobody is judged by it)
            print(f"[research] demand for {t['name']}: {type(e).__name__} {str(e)[:100]}", flush=True)
            t["demand"] = None
        t["pages"] = list({m["url"]: f"{m['title'][:110]} | {m['url']} | {m.get('snippet', '')[:240]}" for m in hits}.values())[:8]
        t["sites"] = len({re.sub(r"^(www|m|blog)\.", "", re.sub(r"^https?://([^/]+).*", r"\1", m["url"])) for m in hits})
        time.sleep(1)
    try:
        r = ai.generate(f"""{guide('CHOOSE_THE_STORY')}

THE STORIES (what the search really found about each):
{json.dumps([{k: t.get(k) for k in ("name", "product", "hook", "pages")} for t in tl], ensure_ascii=False)}

Compare them with each other; use the whole scale; the same mark for everybody helps nobody.
Return JSON: {{"stories":[{{"name":"...","evidence":0-10,"how":0-10,"arc":0-10,"money":0-10,"fresh":0-10,"curiosity":0-10,"format":"film|short|both","why":"one sentence: what makes it the best or not","worry":"the biggest risk, one sentence"}}]}}""",
                        want_json=True, strong=True, max_tokens=4000, temperature=0)
        marks = {squash(x.get("name", "")): x for x in r.get("stories") or [] if isinstance(x, dict)}
    except Exception as e:  # noqa: BLE001 (no good AI free: the order stays, nobody gets a mark)
        print(f"[research] the stories weren't compared ({type(e).__name__})", flush=True)
        marks = {}
    for t in tl:
        x = marks.get(squash(t["name"]))
        pages = t.pop("pages")
        t["urls"] = list(dict.fromkeys(t["urls"] + [p.split(" | ")[1] for p in pages if " | http" in p]))[:6]
        if not x:
            continue
        d = t.get("demand")
        W = {k: w for k, w in WEIGHTS.items() if k != "wanted" or d}
        m = {k: max(0.0, min(10.0, float((d["wanted"] if k == "wanted" else x.get(k)) or 0))) for k in W}
        m["evidence"] = min(m["evidence"], {0: 1, 1: 4, 2: 7}.get(t["sites"], 10))  # (one site alone never proves a story)
        if d and d["wanted"] >= KNOWN and x.get("format") == "short":  # (a subject the press writes about every week carries a film: our own research looks far beyond these few pages)
            x["format"] = "both"
        t.update(marks=m, format=str(x.get("format")) if x.get("format") in ("film", "short", "both") else "both", score=round(sum(m[k] * w for k, w in W.items()) / sum(W.values()), 1), verdict=str(x.get("why") or "")[:240], worry=str(x.get("worry") or "")[:240])
        if d and d["wanted"] < demand.LEAST:  # (the best film about something nobody looks for is shown to nobody)
            t["score"] = min(t["score"], PASS_MARK - .1 if t["format"] != "short" else 4.4)
            t["worry"] = f"hardly anybody watches videos about it (third best by strangers: {d['third']} views). " + t["worry"]
        print(f"[research] {t['name']}: wanted {(d or {}).get('wanted')} ({(d or {}).get('third')} views, small channels {(d or {}).get('small')})", flush=True)
        print(f"[research] {t['name']}: {t['score']} from {t['sites']} site(s). {t['verdict']} Worry: {t['worry']}", flush=True)
    return sorted(tl, key=lambda t: -t.get("score", PASS_MARK))


def topics(n=8):
    from studio import people
    # (20 Dec 2026) everyone already told, being made, said no to, or stopped and still cooling down - matched
    # forgivingly (studio/people.py), not just published films by their exact name
    done = {v.get("subject", v["title"]) for v in variety.load_ledger()["videos"] if v.get("kind", "long") != "short"}
    done |= set(people.names_to_skip())
    from studio import trends
    try:  # (a brief from before 30 Dec 2026 only knew solo founders' own videos: it is made anew once)
        if not json.load(open(trends.OUT, encoding="utf-8")).get("wide"):
            trends.refresh()
    except Exception as e:  # noqa: BLE001
        print(f"[research] the brief stays as it is: {type(e).__name__}", flush=True)
    # Who we look for follows the weekly brief (studio/trends.py), never a fixed list: its own search terms in
    # this year's words, plus the people rising on similar channels. The general words below are only a fallback
    # for a week without a brief (no YouTube keys yet, or the trend check failed).
    fresh = [s for s in trends.notes("searches").split("|") if s.strip()][:6]
    queries = list(fresh or FALLBACK_SEARCHES)
    hot = trends.notes("topics")  # people similar channels are doing well with this month
    for s in [x for x in hot.split("; ") if x][:4]:
        queries.append(f"{s.replace('(', '').replace(')', '')} revenue interview")
    found, hits = [], []
    try:
        hits = demand.rising()
    except Exception as e:  # noqa: BLE001
        print(f"[research] what is rising: {type(e).__name__}", flush=True)
    for v in hits:
        found.append({"title": f"YOUTUBE, {v['views']:,} views on a channel with {v['subscribers']:,} subscribers: {v['title']}", "url": v["url"], "snippet": f"{v['channel']}, {v['published']}"})
    queries += NEWS_SEARCHES
    for q in queries:
        found += search.search(q, 8)
        time.sleep(2)
    hn_q = list(dict.fromkeys([re.sub(r"\s+", " ", re.sub(r"\b20\d\d\b|\bhow (to|i|we)\b", "", q)).strip()
                               for q in fresh[:3]] + FALLBACK_HN))[:5]  # (HN's search wants few words)
    for q in hn_q:
        for h in search.hn(q, 12):
            found.append({"title": h["title"], "url": h["url"], "snippet": f"Hacker News, {h.get('points')} points"})
    # people who sat down for a long talk about how they did it can be told exactly; so they are looked for first
    talks = []
    for q in list(dict.fromkeys([re.sub(r"\b20\d\d\b", "", s).strip() for s in fresh[:3]] + ["bootstrapped AI startup founder", "solo founder AI app revenue", "built AI company founder interview"])):
        talks += [e for e in search.podcasts(q, 25) if e["minutes"] >= 25 and e["date"] >= (datetime.date.today() - datetime.timedelta(days=400)).isoformat()]
        time.sleep(3)
    talks.sort(key=lambda e: e["date"], reverse=True)
    found = [{"title": f"{e['title']} | {e['show']} podcast, {e['minutes']} min, {e['date']}", "url": e["url"], "snippet": e["about"]} for e in talks[:36]] + found
    seen, items = set(), []
    for f in found:
        if f["url"] not in seen:
            seen.add(f["url"])
            items.append(f)
    prompt = (
        "You pick stories for a young YouTube channel about how REAL people and companies make (and lose) money with AI. "
        "From the search results below, list up to %d different stories. THE FIRST QUESTION for each: has a stranger who isn't in tech "
        "already heard of this company, product, person or event, or does it touch their own money or job? Nobody finds a video about a name "
        "nobody knows: a young channel is only shown to people when the SUBJECT is already on their minds. So: products millions use, "
        "companies in the news right now, a rise, a crash, a scandal, a record, a decision that shocked people, and the person at the centre of it. "
        "The lines marked YOUTUBE show what strangers really watched on small channels: look for the subjects behind them, never copy a title or an angle. "
        "A small founder only when the story itself is so surprising that anybody would click without knowing the name. "
        "Then: a clear arc (rise, turning point, price paid), real dated money figures, and enough serious reporting, interviews or own posts to tell exactly how it works. "
        "\"name\" is the person at the centre (for a company: its founder or boss). Strongly prefer stories from the present AI era "
        "(key events in the last 2 years) with a public update in the last 6 months, using the AI tools people are "
        "actually using right now (owner, 20 Dec 2026: what they did and what they use, as it is now; nothing about "
        "who we cover is fixed - follow the brief below, which is rewritten every week from what's rising). %s%sSkip these people, already covered: %s. Skip courses and get-rich-quick offers, politics and wars, somebody's private life, "
        "accusations that no serious outlet reports, and anyone under 18. Only use URLs that appear in the results. \"product\" is the exact name of the product or company as the results write it, never a description.\n\nReturn JSON: {\"topics\": [{\"name\", "
        "\"product\", \"hook\" (the ONE question or contradiction about it that people already wonder about, one sentence: never a list of news), \"why\" (one sentence), \"urls\": [..]}]}\n\nRESULTS:\n%s"
        % (n, f"This week's brief: {trends.notes('brief')} " if trends.notes("brief") else "",
           f"Getting attention on similar channels this month (prefer them when well documented): {hot}. " if hot
           else "", ", ".join(sorted(done)) or "none",
           "\n".join(f"- {i['title']} | {i['url']} | {i.get('snippet', '')[:240]}" for i in items[:110])))
    out = ai.generate(prompt, want_json=True, max_tokens=4000)
    tl = [t for t in (out.get("topics", []) if isinstance(out, dict) else [])
          if isinstance(t, dict) and t.get("name")]
    allowed = {i["url"] for i in items}
    for t in tl:  # pages that really name this person come first; a name that stands in no result is made up
        by_name = [i["url"] for i in items if "youtube.com/watch" not in i["url"] and any(squash(p) in squash(f"{i['title']} {i.get('snippet', '')} {i['url']}")
                                                  for p in person_names(t["name"]) + [q for q in labels(t.get("product", "")) if len(squash(q)) >= 4])]
        t["urls"] = list(dict.fromkeys(by_name + [u for u in t.get("urls", []) if u in allowed]))[:4] if by_name else []
    tl = [t for t in tl if t["urls"]]
    reg = people.load()
    keep = []
    for t in tl:  # the AI may still suggest someone covered, or the same product through another founder
        ok, why = people.check(t["name"], t.get("product", ""), urls=t["urls"], reg=reg)
        if ok and not any(people.find({"people": [{"name": k["name"], "products": [k.get("product", "")]}]},
                                      t["name"], t.get("product", "")) for k in keep):
            keep.append(t)
        elif not ok:
            print(f"[research] skipped {t['name']}: {why}", flush=True)
    tl = compare(keep, items)
    data = {"made": datetime.date.today().isoformat(), "ai": ai.last_model, "topics": tl}
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    json.dump(data, open(os.path.join(ROOT, "data", "topics.json"), "w"), indent=1, ensure_ascii=False)
    return data


# ---------------------------------------------------------------------------------------------------------------
# Sources. Audit, 15 Dec 2026: 95% of the TypingMind facts came from AI-written content farms that copy each other.
# Now: the person's own words first (their site / newsletter archive, their Hacker News comments, interviews and
# podcast transcripts), reputable outlets second, content farms never.

FARMS = re.compile(
    r"indiemakerlist|aiolum|theaireceipts|mrrmaker|onemandb|startupbricks|getlatka|growjo|toolify|futurepedia|"
    r"aitoolsclub|theresanaiforthat|aitools\.|saasworthy|similarweb|zoominfo|rocketreach|apollo\.io|signalhire|"
    r"contactout|crunchbase\.com/person|famousbirthdays|networth|net-worth|wealthy|\.vercel\.app|\.pages\.dev|"
    r"\.netlify\.app|\.webflow\.io|/compare/|-vs-|/alternatives?\b|founderpath|indiepattern|starterpacks?|"
    r"howmuchdoes|incomereport|businessmodelanalyst|productmint|failory\.com/interview", re.I)
REPUTABLE = re.compile(
    r"indiehackers\.com|starterstory\.com|techcrunch\.com|theverge\.com|wired\.com|bloomberg\.com|nytimes\.com|"
    r"wsj\.com|ft\.com|businessinsider\.com|cnbc\.com|fortune\.com|forbes\.com|theinformation\.com|"
    r"news\.ycombinator\.com|producthunt\.com|lennysnewsletter\.com|thehustle\.co|axios\.com|reuters\.com|"
    r"theguardian\.com|bbc\.|economist\.com|fastcompany\.com|inc\.com|podcasts\.apple\.com|wikipedia\.org", re.I)
SOCIAL = re.compile(r"twitter\.com|x\.com/|facebook|instagram|tiktok|linkedin|reddit\.com/user", re.I)
KEYWORDS = re.compile(r"revenue|mrr|arr|launch|built|build|how i|how we|year in review|review|lessons|journey|"
                      r"story|numbers|income|\$|first|story|sold|acquir|growth|marketing|stack|tools|quit|"
                      r"20[1-9]\d", re.I)  # (any year from 2010 on, also after 2029)


def squash(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def mostly_english(text):
    letters = re.findall(r"[^\W\d_]", text[:6000])
    return not letters or sum(1 for c in letters if ord(c) < 0x250) / len(letters) > 0.85


def discover(name, product):
    """The person's own places on the web: one Google-grounded AI call plus searches."""
    found = {"own": [], "hn": "", "interviews": []}
    try:
        txt = ai.generate(
            f"Find where {name} (maker of {product}) publishes in their own words. Search the web. Return ONLY JSON: "
            '{"own_sites": [their personal site, blog, newsletter archive, product blog/changelog URLs], '
            '"hn_username": "their Hacker News username or empty", '
            '"interviews": [URLs of interviews, podcasts with transcripts, or YouTube interviews with them]}',
            search=True, max_tokens=2000, temperature=0.2)
        j = ai.parse_json(txt)
        found["own"] = [u for u in j.get("own_sites", []) if isinstance(u, str) and u.startswith("http")]
        found["hn"] = str(j.get("hn_username") or "").strip().lstrip("@")
        found["interviews"] = [u for u in j.get("interviews", []) if isinstance(u, str) and u.startswith("http")]
        found["interviews"] += [x["url"] for x in ai.last_sources if x.get("url")]
    except Exception as e:
        print(f"[research] discover: {type(e).__name__} {str(e)[:120]}", flush=True)
    # without the AI too: their own domains from plain searches (e.g. tonydinh.com, news.tonydinh.com,
    # typingmind.com/blog). Google-grounded AI calls aren't always in the free allowance.
    for q in (f"{name}", f"{name} blog", f"{name} newsletter", f"{product} blog", f"{product} changelog"):
        for r in search.search(q, 8):
            host = urlparse(r["url"]).netloc.replace("www.", "").lower()
            first = host.split(".")[0] if not host.startswith(("news.", "blog.")) else host.split(".")[1]
            if squash(first) in (squash(name), squash(product)) and not FARMS.search(r["url"]):
                found["own"].append(r["url"])
        time.sleep(2)
    found["own"] = list(dict.fromkeys(found["own"]))
    return found


def crawl_own(root, name, product, limit=16):
    """The best pages of a founder's own site: index pages + sitemap, ranked by story keywords."""
    cands = {}
    for idx in [root] + [root.rstrip("/") + p for p in ("/blog", "/archive", "/posts", "/writing", "/notes")]:
        for u, a in search.links(idx):
            cands.setdefault(u, a)
        time.sleep(1)
    for u in search.sitemap(root):
        cands.setdefault(u.rstrip("/"), "")
    keys = [squash(product), squash(name.split()[-1])]

    def score(item):
        u, a = item
        t = (u + " " + a).lower()
        return (3 * any(k and k in squash(t) for k in keys)) + len(KEYWORDS.findall(t)) - (u.rstrip("/") == root.rstrip("/"))
    cands = {u: a for u, a in cands.items() if not re.search(r"/(skills?|templates?|prompts?|docs|help|pricing|"
                                                             r"legal|careers|jobs|affiliates?)/", u, re.I)}
    ranked = sorted(cands.items(), key=score, reverse=True)
    return [u for u, _ in ranked if score((u, cands[u])) > 0][:limit]


def spoken_interviews(name, product, label=""):
    """Podcast episodes in which this person talks about this business: he must be named, and so must the product (or, when the label names
    none, a business), so that a namesake never gets in. The long ones first."""
    out, seen = [], set()
    for q in dict.fromkeys([f"{name} {product}".strip(), name]):
        for e in search.podcasts(q, 20):
            t = f"{e['title']} {e['about']}"
            if e["url"] in seen or not e["audio"] or e["minutes"] < 12 or not any(squash(n) in squash(t) for n in person_names(name)):
                continue
            seen.add(e["url"])
            if is_about(f"{t} {e['show']}", name, label or product):
                out.append(e)
        time.sleep(3)
    return sorted(out, key=lambda e: (-min(e["minutes"], 60), e["date"]))


def hear(name, product, pages, want=2, tries=7):
    """Podcasts listened to and written down, until two were heard: how, why and what went wrong, in their own words. Returns how many."""
    label = (labels(product) or [""])[0]
    got = 0
    for e in spoken_interviews(person_names(name)[0], label, product)[:tries]:
        if got >= want:
            break
        if e["url"] in pages and len(pages[e["url"]]["text"]) > 8000:
            continue
        t = search.listen(e["audio"], 75 if not got else 45)  # (Whisper's free allowance is two hours of sound an hour)
        if len(t) > 3000:
            pages[e["url"]] = {"text": f"{e['show']}: {e['title']} ({e['date']}). {t}"[:110000], "tier": "primary"}
            got += 1
            print(f"[research] heard: {e['title'][:80]} ({e['minutes']} min, {len(t.split())} words)", flush=True)
    return got


ANGLES = ["{p} revenue {y}", "{p} losses spending {y}", "{p} valuation funding round {y}", "{p} data center deal billion", "{p} lawsuit {y}", "{p} profit when", "{p} users customers number {y}",
          "{p} rivals market share {y}", "{p} investors worry", "{n} {p} board conflict", "{p} latest results {last}"]


def press(name, product, question, pages, most=26, per_site=4):
    """A subject the papers write about: dated reports from serious outlets that answer the film's question. The founder's podcasts and maker forums hold none of
    the money (the first try on OpenAI brought 66 facts and not one about its income today)."""
    p, yr, n = (labels(product) or [name])[0], datetime.date.today().year, 0
    qs = [a.format(p=p, n=person_names(name)[0], y=yr, last=f"{datetime.date.today():%B %Y}") for a in ANGLES]
    try:
        r = ai.generate(f"""A documentary asks: "{question}" (about {p}, today is {datetime.date.today()}). Which 10 searches would an experienced business reporter make in a news archive to answer it with hard figures: money in, money out, who pays, contracts, conflicts, setbacks, rivals, the newest numbers? Short search phrases of 3 to 7 words, each naming {p}.
Return JSON {{"searches":["..."]}}""", want_json=True, max_tokens=600, job="bulk")
        qs = [str(q)[:90] for q in r.get("searches") or [] if squash(p) in squash(str(q))][:10] + qs
    except Exception as e:  # noqa: BLE001
        print(f"[research] the reporter's searches: {type(e).__name__}", flush=True)
    found, sites = {}, {}
    for q in list(dict.fromkeys(qs))[:16]:
        for x in search.news(q, 8):
            found.setdefault(x["url"].split("?")[0], x)
        time.sleep(1)
    # the newest first, but never all from one house
    for u, x in sorted(found.items(), key=lambda kv: kv[1].get("date") or "", reverse=True):
        site = re.sub(r"^www\.", "", urlparse(u).netloc)
        if n >= most or sites.get(site, 0) >= per_site or u in pages:
            continue
        t = search.read(u)
        t = t if len(t) > 1200 else x.get("text") or t
        if len(t) > 900 and mostly_english(t) and squash(p) in squash(t[:60000]):
            pages[u] = {"text": t[:60000], "tier": "reputable", "date": x.get("date") or search.PUBLISHED.get(u, "")}
            sites[site] = sites.get(site, 0) + 1
            n += 1
        time.sleep(1)
    print(f"[research] press: {n} reports from {len(sites)} outlets out of {len(found)} found", flush=True)
    return n


def gather(name, product, max_primary=18, max_reputable=8, max_other=3, given=()):
    """Pages to read, best sources first (given: the pages the story was found on). Returns {url: {"text", "tier"}}."""
    label, names = product, person_names(name)
    product, name = (labels(product) or [""])[0], names[0]  # (searches want the real name, not the whole label)
    found = discover(name, product or label)
    pages = {}

    def add(url, text, tier):
        url = url.split("?")[0].split("#")[0].rstrip("/") if "ycombinator" not in url else url
        if url in pages:
            return False
        # it must be about THIS person's story: the product is named (a surname alone matched a different
        # "Tony Dinh" talking about home loans), unless it is their own site or their own HN history
        body = squash(text[:60000])
        about = is_about(text, name, label) or (tier == "primary" and squash(name) in body)
        # a small site must also name the person: a blog about someone else's apps made WITH the product put that
        # stranger's revenue into Base44's file (24 Dec 2026)
        if tier == "other" and not names_person(text[:60000], name):
            about = False
        if len(text) > 600 and mostly_english(text) and about and url not in pages:
            pages[url] = {"text": text, "tier": tier, **({"date": search.PUBLISHED[url]} if url in search.PUBLISHED else {})}
            return True
        return False

    # 1. their own site(s)
    root_of = lambda u: f"{urlparse(u).scheme}://{urlparse(u).netloc}"  # noqa: E731
    roots = list(dict.fromkeys(root_of(u) for u in found["own"]))
    strangers = {r for r in roots if not really_theirs(r, name)}
    if strangers:
        print(f"[research] same name, not shown to be {name}'s: {', '.join(sorted(strangers))}", flush=True)
    roots = [r for r in roots if r not in strangers]
    primary_urls = [u for u in found["own"] if root_of(u) in roots]
    primary_urls += [r + "/pricing" for r in roots[:3] if product and squash(product) in squash(urlparse(r).netloc)]  # (who pays, for what, how much)
    for r in roots[:4]:
        primary_urls += crawl_own(r, name, product)
    n_primary = 0
    for u in dict.fromkeys(primary_urls):
        if n_primary >= max_primary - 4:
            break
        if not FARMS.search(u) and add(u, search.read(u), "primary"):
            n_primary += 1
        time.sleep(1)
    # 2. their own Hacker News comments and posts (first person, dated)
    users = [found["hn"]] if found["hn"] else []
    if not users:
        authors = search.hn_authors(product) if product else []
        # (who posts about a product often is mostly not its maker: the account must carry the person's name)
        parts = [squash(w) for n in names for w in n.split() if len(w) >= 3]
        users = [a for a in dict.fromkeys(authors) if authors.count(a) >= 2 and
                 (squash(name) in squash(a) or sum(w in squash(a) for w in parts) >= 2 or
                  any(len(w) >= 5 and w in squash(a) for w in parts))][:1]
    for user in users:
        posts = (search.hn_by(user, product.split()[0]) if product else []) + search.hn_by(user, "")
        seen, txt = set(), []
        for x in sorted(posts, key=lambda x: x["date"]):
            if x["url"] not in seen:
                seen.add(x["url"])
                txt.append(f"[{x['date']}] {x['text']}")
        if txt and add(f"https://news.ycombinator.com/threads?id={user}", "\n".join(txt)[:60000], "primary"):
            n_primary += 1
    # 3. interviews and podcasts (their words), incl. YouTube transcripts
    queries = [f"{name} interview", f"{name} podcast {product}", f'"{name}" {product} transcript',
               f"{name} {product} indie hackers", f"{name} {product} starter story", f"{product} founder {name} story"]
    if product:  # the business around the person: a film that knows only the founder's side is an advert
        queries += [f"{product} competitors alternative founder", f"{product} criticism problems lawsuit OR outage OR churn", f"{product} pricing costs margin"]
    queries = [re.sub(r"\s+", " ", q).strip() for q in queries]
    results = []
    for q in queries:
        results += search.search(q, 8)
        time.sleep(2)
    urls = list(dict.fromkeys(list(given) + found["interviews"] + [r["url"] for r in results]))
    yt = [u for u in urls if re.search(r"youtube\.com/watch|youtu\.be/", u)][:3]
    for u in yt:
        t = search.yt_transcript(u)
        if t and add(u, t[:60000], "primary"):
            n_primary += 1
    # 3b. podcasts, heard and written down: how, why and what went wrong, in their own words
    n_primary += hear(name, product, pages)
    # 4. everything else, tiered BEFORE reading: farms dropped, reputable first, a few others at most
    rest = [u for u in urls if u not in pages and not FARMS.search(u) and not SOCIAL.search(u)
            and not re.search(r"youtube\.com|youtu\.be", u)]
    rep = [u for u in rest if REPUTABLE.search(u)]
    own = [u for u in rest if root_of(u) in roots or any(squash(n) in squash(urlparse(u).netloc) for n in names)]
    other = [u for u in rest if u not in rep and u not in own]
    for u in own:
        if n_primary < max_primary and add(u, search.read(u), "primary"):
            n_primary += 1
    n = 0
    for u in rep:
        if n < max_reputable and add(u, search.read(u), "reputable"):
            n += 1
        time.sleep(1)
    n = 0
    for u in other:  # might be a real interview on a small site; the ledger ranks it below primary/reputable
        if n < max_other and add(u, search.read(u), "other"):
            n += 1
        time.sleep(1)
    w = search.wiki(name) or (search.wiki(product) if product else "")
    if w:
        add(f"https://en.wikipedia.org/wiki/{(name if search.wiki(name) else product).replace(' ', '_')}", w,
            "reputable")
    tiers = {}
    for u, p in pages.items():
        tiers[p["tier"]] = tiers.get(p["tier"], 0) + 1
    print(f"[research] pages: {tiers} (HN user: {users[0] if users else 'not found'})", flush=True)
    return pages


JOURNEY = """their real
journey: who they were before, what changed, exactly how they built and grew it (steps in order, tools and what each
was for, time, cost, channels, prices), setbacks and what they cost, results with dates, and where they are now."""
BUSINESS = """this question: "{question}"
Look for: how much money comes in and from whom, how much goes out and for what, prices, losses, investments, contracts and promises with their sums, numbers of
users and customers, decisions and who fought about them, what went wrong, what rivals do, what is still unknown; each with its date. Facts about the technology only
when they explain the money or the conflict. Leave out opinions without substance and general remarks about AI."""

EXTRACT = """Below is a web page{part} about {name} and {product}. It is research for a documentary about {aim}{when}
Rules:
- "date" and "page_date": only what the page says or what stands above. Never guess a year.
- Only facts that are on this page. Never add anything. Copy an EXACT phrase or sentence from the page as "quote"
  (12-40 words, unchanged).
- "speaker": "subject" if {name} wrote or said it (their post, their comment, them speaking in an interview),
  "writer" if a journalist/site states it, "other" if someone else said it.
- "first_person": true only if the quote is {name}'s own words ("I", "we") - these are gold.
- In a transcript nobody's name stands beside the words: the host asks and praises, the guest answers and says "I" and "we" about the
  business. Mark "subject" only what is clearly the guest speaking; when unsure, "other".
- One fact per claim, but keep the link between a tool and what it was used for, and between an action and its result.
- Write "claim" in plain English (translate if the page isn't English; then copy the quote in its language).
Return JSON {{"page_date": "YYYY-MM-DD or YYYY-MM or YYYY of the page itself, or empty",
"claims": [{{"claim": "...", "quote": "...", "date": "YYYY or YYYY-MM the fact happened, or empty",
"kind": "event|number|tool|step|channel|cost|setback|quote|background|status",
"phase": "before|first_product|audience|build|launch|growth|setback|now",
"speaker": "subject|writer|other", "first_person": true/false, "self_reported": true/false,
"tool": "tool or service name, or empty", "purpose": "what the tool was used for, or empty",
"result": "what happened because of it, or empty"}}]}}

PAGE ({url}):
{text}"""


def said_when(date, text, page_date=""):
    """A year has to stand in the text or follow from the page's own date ("last year"). "11 December" on an undated page became 2024 in a film's facts, two years off (30 Dec 2026)."""
    y = str(date or "")[:4]
    if not y.isdigit():
        return ""
    near = {str(int(page_date[:4]) - k) for k in (0, 1)} if str(page_date)[:4].isdigit() else set()
    return str(date) if y in text or y in near or f"'{y[2:]}" in text or f"’{y[2:]}" in text else ""


def extract(name, product, url, page, chunk=12000, question=""):
    """Primary pages are read completely (up to 8 pieces); other pages up to 3 pieces that mention them."""
    text = page["text"]
    limit = 8 if page["tier"] == "primary" else 3
    pieces = [text[i:i + chunk] for i in range(0, min(len(text), chunk * limit), chunk)] or [text]
    keys = [k.lower() for k in (person_names(name)[0].split()[-1], (labels(product) or product.split() or [""])[0].split()[0]) if len(k) > 2]
    if page["tier"] != "primary":
        pieces = [p for i, p in enumerate(pieces) if i == 0 or any(k in p.lower() for k in keys)]
    out, known_date = [], str(page.get("date") or "")
    page_date = known_date
    aim = BUSINESS.format(question=question) if question else JOURNEY
    for n, piece in enumerate(pieces):
        part = f" (part {n + 1} of {len(pieces)})" if len(pieces) > 1 else ""
        try:
            r = ai.generate(EXTRACT.format(part=part, name=name, product=product, url=url, text=piece, aim=aim, when=f"\nThis page was published on {known_date}." if known_date else ""),
                            want_json=True, max_tokens=3500, job="bulk")
        except ai.AIUnavailable:
            raise
        except Exception as e:
            print(f"[research] extract {url[:60]}: {type(e).__name__} {e}", flush=True)
            continue
        if isinstance(r, dict):
            page_date = page_date or said_when(r.get("page_date"), text)
            out += [c for c in r.get("claims", []) if isinstance(c, dict)]
        time.sleep(2)
    for c in out:
        c["page_date"] = page_date
        c["date"] = said_when(c.get("date"), text, page_date)
        if page_date[:4].isdigit() and (c.get("date") or "")[:4].isdigit() and c["date"][:7] > page_date[:7]:
            c["date"] = ""  # a fact can't have happened after the page reporting it was written
    return out


# ---------------------------------------------------------------------------------------------------------------
# Ledger: duplicates merged, conflicts settled by source quality, real corroboration, process sheets per phase.

TIER_RANK = {"primary": 0, "reputable": 1, "other": 2, "aggregator": 3}
PHASES = ["before", "first_product", "audience", "build", "launch", "growth", "setback", "now"]


def numbers(text):
    """Numbers that can corroborate, read with their unit ("$1.2M" = "1,200,000"): the same parser the script
    writer's number check uses, so research and script agree on what a figure is."""
    from studio.screenwriter import numbers_of
    return numbers_of(text)


def words(text):
    return set(w for w in re.findall(r"[a-z]{4,}", (text or "").lower()))


UNITS = {"million", "billion", "thousand", "hundred", "dollars", "percent", "about", "over", "more", "than", "with", "from",
         "that", "this", "were", "have", "been", "their", "them", "they", "into", "after", "before", "which", "when"}


def ledger(claims, about=""):
    """Merge near-duplicates (the same figures and similar wording; the better source wins and records the others as
    support), then mark claims 'strong' only if their source is primary/reputable or a primary/reputable claim
    reports the same figure about the same thing (not just the same number: "15 users" says nothing about "15
    employees"). Claims with different figures are never merged, however alike they sound ("$1 million in 2025" /
    "$5 million in 2025"): that is a conflict, and both must stay visible. about: the names in the story, which
    stand in every claim and prove nothing."""
    common = UNITS | words(about)
    claims.sort(key=lambda c: (TIER_RANK.get(c["source"], 3), not c.get("first_person")))
    kept = []
    for c in claims:
        cn, cw = numbers(c.get("claim", "") + " " + c.get("quote", "")), words(c.get("claim"))
        dup = None
        for k in kept:
            kn = k["_n"]
            sim = len(cw & k["_w"]) / max(1, len(cw | k["_w"]))
            if numbers(c.get("claim")) == numbers(k.get("claim")) and ((cn and cn == kn and sim > 0.3) or sim > 0.75):
                dup = k
                break
        if dup:
            dup.setdefault("also", []).append(c["url"])
        else:
            c["_n"], c["_w"] = cn, cw
            kept.append(c)
    good = [c for c in kept if c["source"] in ("primary", "reputable")]
    for c in kept:
        mine = numbers(c.get("claim"))  # (years and small counts are never in it)
        c["strong"] = c["source"] in ("primary", "reputable") or any(
            mine and mine <= g["_n"] and (c["_w"] & g["_w"]) - common for g in good)
    for c in kept:
        c.pop("_n", None)
        c.pop("_w", None)
    return kept


SHEET = """You are the research editor for a documentary about {name} and {product}. Below are verified facts for one
phase of their journey: "{phase}". Each has an id, the source quality (primary = their own words, reputable,
other), a date, the fact and its exact quote.
Make a PROCESS SHEET that a scriptwriter can use to tell exactly how it happened. Use only these facts; cite ids.
When facts conflict (different numbers or dates for the same thing), pick the best-sourced one, and list the others
under "conflicts" with why they lost. Keep the order of events real.
Return JSON {{"phase": "{phase}", "summary": "3-5 plain sentences",
"timeline": [{{"date": "YYYY-MM or YYYY", "what": "...", "ids": ["C001"]}}],
"steps": [{{"order": 1, "what": "what they did", "tool": "", "purpose": "", "time": "", "cost": "", "result": "",
"ids": []}}],
"numbers": [{{"metric": "e.g. MRR", "value": "...", "date": "...", "ids": []}}],
"setbacks": [{{"what": "...", "cost": "money/time/customers lost", "date": "", "ids": []}}],
"quotes": [{{"text": "their exact words from a quote field", "date": "", "ids": []}}],
"conflicts": [{{"about": "...", "chosen": "...", "rejected": "...", "why": "..."}}],
"gaps": ["what a viewer would want to know about this phase that these facts don't answer"]}}

FACTS:
{facts}"""


def sheets(name, product, claims, budget_chars=18000):
    out = {}
    ids = {c["id"] for c in claims}
    for ph in PHASES:
        cs = [c for c in claims if c.get("phase") == ph]
        if ph == "setback":
            cs += [c for c in claims if c.get("kind") == "setback" and c.get("phase") != "setback"]
        if not cs:
            continue
        cs.sort(key=lambda c: (TIER_RANK.get(c["source"], 3), c.get("date") or "9999"))
        lines, size = [], 0
        for c in cs:
            ln = (f"{c['id']} [{c['source']}{', their words' if c.get('first_person') else ''}] "
                  f"{c.get('date') or c.get('page_date') or 'undated'}: {c['claim']} | \"{c['quote']}\"")
            if size + len(ln) > budget_chars:
                break
            lines.append(ln)
            size += len(ln)
        lines.sort(key=lambda ln: ln.split(": ")[0].split()[-1])
        try:
            r = ai.generate(SHEET.format(name=name, product=product, phase=ph, facts="\n".join(lines)),
                            want_json=True, max_tokens=4000, job="bulk")
        except ai.AIUnavailable:
            raise
        except Exception as e:
            print(f"[research] sheet {ph}: {type(e).__name__} {e}", flush=True)
            continue
        if not isinstance(r, dict):
            continue
        for key in ("timeline", "steps", "numbers", "setbacks", "quotes"):  # drop anything citing no real fact
            r[key] = [x for x in r.get(key, []) if isinstance(x, dict) and set(x.get("ids", [])) & ids]
        out[ph] = r
    return out


MONEY = re.compile(r"[$€£₹]\s?\d|\b\d[\d,.]*\s?(?:k|m|million|billion|thousand)?\s?(?:dollars|euros|usd|mrr|arr)\b|"
                   r"\b(?:revenue|mrr|arr|income|profit|sales)\b[^.]*\d", re.I)
# where someone stands today: a figure, or an event that changed their situation (sold, acquired, hired, shut down).
# Plain titles ("Roadmap for 2027") are not a status.
STATUS = re.compile(r"\d[\d,.]*\s?[km+]?\s?(?:million\s)?(?:users|customers|subscribers|people|employees|downloads)|"
                    r"\b(?:acquire[sd]?|acquisition|sold|shut down|hired|profitable|earn(?:s|ed)|revenue|customers)\b", re.I)


def coverage(res):
    """What a 15-minute 'exactly how they did it' film needs. Returns the list of gaps (empty = ready to write)."""
    cl = [c for c in res["claims"] if c.get("strong")]
    if res.get("question"):  # (a well-known company: the question decides, not somebody's life)
        old = (datetime.date.today() - datetime.timedelta(days=400)).isoformat()[:7]
        when = lambda c: str(c.get("date") or c.get("page_date") or "")  # noqa: E731
        money = [c for c in cl if MONEY.search(c["claim"]) and when(c)]
        new = [c for c in money if when(c)[:7] >= old]
        site = lambda c: re.sub(r"^https?://(www\.)?([^/]+).*", r"\2", c.get("url") or "")  # noqa: E731
        gaps = []
        if len(money) < 15 or len(new) < 8 or len({site(c) for c in new}) < 3:
            gaps.append(f"a dated money series: {len(money)} dated sums, {len(new)} of them from the last year, from {len({site(c) for c in new})} outlets (15, 8 and 3 are needed)")
        if sum(1 for c in cl if c.get("kind") == "setback" or c.get("phase") == "setback") < 3:
            gaps.append("at least one real setback and what it cost")
        if len(cl) < 60:
            gaps.append(f"too few solid facts for the question ({len(cl)} of 60)")
        return gaps
    sh = res.get("sheets", {})
    gaps = []
    if sum(c.get("phase") == "before" for c in cl) < 3:
        gaps.append("who they were before (job, situation, money) - at least 3 solid facts")
    # judged by what the fact says, not by the label the extractor gave it: "$1 million ARR three weeks after launch"
    # is a money fact even when it is filed as an "event"
    money = [c for c in cl if MONEY.search(c["claim"]) and (c.get("date") or c.get("page_date"))]
    if len(money) < 3:
        gaps.append("a dated money series (revenue / MRR / sales at several points in time)")
    steps = sum(len(sh.get(p, {}).get("steps", [])) for p in ("build", "first_product", "launch"))
    tools = {c.get("tool", "").lower() for c in cl if c.get("tool")}
    if steps < 4 or len(tools) < 2:
        gaps.append("the build: at least 4 concrete steps and 2 named tools with what they were used for")
    if not any(c.get("kind") == "setback" or c.get("phase") == "setback" for c in cl):
        gaps.append("at least one real setback and what it cost")
    if sum(1 for c in cl if c.get("first_person")) < 5:
        gaps.append("at least 5 quotes in their own words (their posts, comments or interviews)")
    yr = datetime.date.today().year

    def recent(c):
        d = c.get("date") or c.get("page_date") or ""
        return d[:4].isdigit() and int(d[:4]) >= yr - 1
    if not any(c.get("phase") in ("now", "growth", "launch") and recent(c) and c["source"] in ("primary", "reputable")
               and (MONEY.search(c["claim"]) or STATUS.search(c["claim"])) for c in cl):
        gaps.append(f"where they are now ({yr - 1}-{yr}), dated, from their own words or a reputable source")
    if sum(1 for c in res["claims"] if c["source"] == "primary") < 15:
        gaps.append("too few facts from their own words (fewer than 15 primary facts)")
    return gaps


def short_ok(res):
    """Is there enough for a Short of its own? One thing told to its end: solid facts, something with figures, something about how."""
    cl = [c for c in res.get("claims") or [] if c.get("strong")]
    return len(cl) >= 20 and any(MONEY.search(c["claim"]) for c in cl) and sum(bool(c.get("tool")) or c.get("kind") in ("step", "setback", "decision", "event") or c.get("phase") in ("build", "launch", "first_product", "setback", "growth") for c in cl) >= 4


SOFT = ("who they were before", "at least one real setback", "where they are now")


def good_enough(res):
    """A 6-9 minute documentary doesn't need everything: one softer gap is fine when the rest is rich (the writer then simply
    doesn't tell that part, or says that a figure is old). The money and how it was built are never optional."""
    gaps = res.get("gaps") or []
    strong = sum(1 for c in res.get("claims") or [] if c.get("strong"))
    # A story everybody reports on (a known company, an event) is told from serious outlets, not from the founder's blog: then his life before, his own
    # posts and the names of his tools may be missing, as long as the money, what happened and where it stands now are solid.
    if res.get("question"):
        return not any(g.startswith(("a dated money series", "too few")) for g in gaps)
    papers = [c for c in res.get("claims") or [] if c.get("strong") and c.get("source") == "reputable"]
    sites = {re.sub(r"^https?://(www\.)?([^/]+).*", r"\2", c.get("url") or "") for c in papers}
    if len(papers) >= 40 and len(sites) >= 4 and not any(g.startswith(("a dated money series", "where they are now")) for g in gaps):
        return True
    return not gaps or (len(gaps) == 1 and gaps[0].startswith(SOFT) and strong >= 60)


GAP_QUERIES = {
    "who they were before": ["{name} before {product} job", "{name} background career", "{name} quit job"],
    "a dated money series": ["{product} revenue MRR", "{name} {product} monthly revenue", "{name} income report"],
    "the build": ["{name} how I built {product}", "{product} tech stack", "{name} {product} launch post"],
    "setback": ["{name} {product} mistake", "{name} failed", "{name} {product} problem lessons"],
    "own words": ["{name} blog", "{name} newsletter", "{name} podcast interview"],
    "where they are now": ["{name} {product} {year}", "{name} latest", "{product} {year} update"],
    "primary facts": ["{name} blog {product}", "{name} interview transcript"],
}


def deepen(name, product, gaps, pages, per_gap=3, question=""):
    """A second, targeted search for what the coverage check found missing."""
    yr = datetime.date.today().year
    if question:
        added = press(name, product, question + " " + "; ".join(gaps)[:200], pages, most=16)
        if added:
            return added
    key = [w.lower() for w in (name.split()[-1], product.split()[0]) if len(w) > 2]
    added = 0
    for g in gaps:
        qs = next((v for k, v in GAP_QUERIES.items() if k.split()[0] in g and k.split()[-1] in g), None) or \
            next((v for k, v in GAP_QUERIES.items() if any(w in g for w in k.split()[-2:])), [])
        n = 0
        for q in qs:
            for r in search.search(q.format(name=person_names(name)[0], product=(labels(product) or [""])[0], year=yr), 6):
                u = r["url"]
                if n >= per_gap or u in pages or FARMS.search(u) or SOCIAL.search(u) or re.search(r"youtu", u):
                    continue
                t = search.read(u)
                if len(t) > 600 and mostly_english(t) and is_about(t, name, product):
                    tier = "reputable" if REPUTABLE.search(u) else "other"
                    pages[u] = {"text": t, "tier": tier}
                    n += 1
                    added += 1
                time.sleep(1)
            time.sleep(2)
    print(f"[research] deepen: {added} more pages for: {'; '.join(gaps)}", flush=True)
    return added


def story_entry(slug):
    try:
        return json.load(open(os.path.join(ROOT, "data", "state.json"), encoding="utf-8"))["videos"].get(slug) or {}
    except (OSError, ValueError, KeyError):
        return {}


def asks(slug):
    """The question a film about a well-known subject was chosen for; empty for a founder's story, which is researched the way it was."""
    v = story_entry(slug)
    return str(v.get("hook") or f"How does {v.get('product')} really make its money, and what does it cost?") if (v.get("wanted") or 0) >= KNOWN else ""


def story_pages(slug):
    """The pages this story was found on (kept by the conductor): they are read first, they started it."""
    try:
        v = json.load(open(os.path.join(ROOT, "data", "state.json"), encoding="utf-8"))["videos"].get(slug) or {}
    except (OSError, ValueError, KeyError):
        return []
    return [u for u in v.get("topic_urls") or [] if isinstance(u, str) and u.startswith("http")]


def dossier(name, product, slug, deepen_gaps=False):
    """Pages read and facts extracted are saved as they go (research_progress.json), so when the free AIs run out
    the next try continues with the pages not yet done instead of starting over."""
    d = os.path.join(ROOT, "episodes", slug)
    os.makedirs(d, exist_ok=True)
    prog_p = os.path.join(d, "research_progress.json")
    prog = json.load(open(prog_p, encoding="utf-8")) if os.path.exists(prog_p) else {}
    if prog.get("who") != [name, product] or prog.get("version") != 4:
        prog = {"who": [name, product], "version": 4}
    question = asks(slug)
    if not prog.get("pages"):
        got = {}
        if question:
            press(name, product, question, got)
        for u, p in (gather(name, product, 6, 4, 2, given=story_pages(slug)) if len(got) >= 12 else gather(name, product, given=story_pages(slug))).items():
            got.setdefault(u, p)
        prog["pages"] = got
        json.dump(prog, open(prog_p, "w", encoding="utf-8"), ensure_ascii=False)
    pages = prog["pages"]
    if deepen_gaps == "again" and not prog.get("again"):  # a last round with Google's search back: what the first ones had to do without
        have = len(pages)
        for u, p in gather(name, product, given=story_pages(slug)).items():
            pages.setdefault(u, p)
        hear(name, product, pages)
        print(f"[research] once more, rested: {len(pages) - have} new pages", flush=True)
        prog.update(again=True, deepened=False)
        prog.pop("sheets", None)
    if deepen_gaps == "hear":
        if hear(name, product, pages):
            prog.pop("sheets", None)
            json.dump(prog, open(prog_p, "w", encoding="utf-8"), ensure_ascii=False)
    elif deepen_gaps and not prog.get("deepened"):
        hear(name, product, pages) and prog.pop("sheets", None)
        prev = json.load(open(os.path.join(d, "research.json"))) if os.path.exists(os.path.join(d, "research.json")) else {}
        if deepen(name, product, prev.get("gaps", []), pages, question=question):
            prog.pop("sheets", None)  # recompute with the new facts
        prog["deepened"] = True
        json.dump(prog, open(prog_p, "w", encoding="utf-8"), ensure_ascii=False)
    order = sorted(pages, key=lambda u: TIER_RANK.get(pages[u]["tier"], 3))
    done = prog.setdefault("done", {})  # url -> [claims verified on that page, rejected count]
    for url in order:
        if url in done:
            continue
        nt = norm(pages[url]["text"])
        got, rej = [], 0
        for c in extract(name, product, url, pages[url], question=question):
            q = norm(c.get("quote", ""))
            # the quote must really be on the page, and every figure in the claim must be in that quote (the claim
            # is the AI's paraphrase: it may not add numbers the person never wrote)
            if len(q) >= 12 and q in nt and numbers(c.get("claim", "")) <= numbers(c.get("quote", "")):
                c["url"] = url
                got.append(c)
            else:
                rej += 1
        done[url] = [got, rej]
        json.dump(prog, open(prog_p, "w", encoding="utf-8"), ensure_ascii=False)
    claims = [dict(c, source=pages[url]["tier"]) for url in order for c in done.get(url, [[], 0])[0]]
    rejected = sum(done.get(url, [[], 0])[1] for url in pages)
    for c in claims:  # a page quoting someone else isn't "their own words"
        if c.get("speaker") != "subject":
            c["first_person"] = False
        if c["source"] == "primary" and c.get("speaker") == "other":
            c["source"] = "other"
    claims = ledger(claims, f"{name} {product}")
    for i, c in enumerate(claims, 1):
        c["id"] = f"C{i:03d}"
    if "sheets" not in prog:
        prog["sheets"] = sheets(name, product, claims)
        json.dump(prog, open(prog_p, "w", encoding="utf-8"), ensure_ascii=False)
    out = {"version": 2, "subject": name, "product": product, "made": datetime.date.today().isoformat(),
           "ai": ai.last_model, "pages": {u: pages[u]["tier"] for u in order}, "claims": claims,
           "sheets": prog["sheets"], "rejected_unverified": rejected, **({"question": question} if question else {})}
    out["gaps"] = coverage(out)
    json.dump(out, open(os.path.join(d, "research.json"), "w"), indent=1, ensure_ascii=False)
    tiers = {}
    for c in claims:
        tiers[c["source"]] = tiers.get(c["source"], 0) + 1
    print(f"[research] {len(claims)} facts after merging duplicates {tiers}, {rejected} dropped (quote not on the "
          f"page); first-person quotes: {sum(1 for c in claims if c.get('first_person'))}", flush=True)
    print("[research] gaps: " + ("; ".join(out["gaps"]) or "none - ready to write"), flush=True)
    return out


if __name__ == "__main__":
    if sys.argv[1] == "topics":
        r = topics()
        for t in r["topics"]:
            print(f"- {t['name']} ({t['product']}): {t['hook']}")
    else:
        dossier(*sys.argv[2:5], deepen_gaps=sys.argv[5] if len(sys.argv) > 5 and sys.argv[5] in ("deepen", "again", "hear") else False)
