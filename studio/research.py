"""Stage 3 research: find story candidates, then build a verified fact ledger for the chosen one.

python studio/research.py topics                 -> data/topics.json (candidates with sources; owner picks one)
python studio/research.py dossier "<name>" "<product>" <slug>
                                                 -> episodes/<slug>/research.json (only verified claims)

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
from studio import ai, search, variety  # noqa: E402


def norm(s):
    s = s.lower().replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').replace("–", "-")
    return re.sub(r"[^a-z0-9$%.,' ]+", " ", re.sub(r"\s+", " ", s)).strip()


def topics(n=8):
    done = {v.get("subject", v["title"]).lower() for v in variety.load_ledger()["videos"]}
    queries = ["solo founder AI app revenue interview", "indie hacker AI product $ per month story",
               "built an AI tool in a weekend revenue", "AI startup bootstrapped one person million revenue",
               "starter story AI business founder", "student built AI app revenue"]
    found = []
    for q in queries:
        found += search.search(q, 8)
        time.sleep(2)
    for h in (search.hn("AI revenue solo", 15) + search.hn("Show HN AI made", 10) + search.hn("my AI SaaS MRR", 10)
              + search.hn("indie hacker AI app revenue", 10)):
        found.append({"title": h["title"], "url": h["url"], "snippet": f"Hacker News, {h.get('points')} points"})
    seen, items = set(), []
    for f in found:
        if f["url"] not in seen:
            seen.add(f["url"])
            items.append(f)
    prompt = (
        "You pick stories for a YouTube channel about REAL people who used AI to build a business and make money. "
        "From the search results below, list up to %d different people whose story is well documented in public "
        "(interviews, their own posts, revenue they shared). Prefer people who explained HOW they did it in detail "
        "(their tools, steps, marketing, numbers) in their own blog posts, threads or podcast interviews, and clear "
        "arcs: struggle, a turning point, specific tools, real numbers. Skip these people, already covered: %s. Skip big companies, scams, get-rich-quick "
        "and anyone under 18. Only use URLs that appear in the results.\n\nReturn JSON: {\"topics\": [{\"name\", "
        "\"product\", \"hook\" (one sentence), \"why\" (one sentence), \"urls\": [..]}]}\n\nRESULTS:\n%s"
        % (n, ", ".join(sorted(done)) or "none",
           "\n".join(f"- {i['title']} | {i['url']} | {i.get('snippet', '')[:200]}" for i in items[:80])))
    out = ai.generate(prompt, want_json=True, max_tokens=4000)
    tl = [t for t in out.get("topics", []) if t.get("name") and t["name"].lower() not in done]
    allowed = {i["url"] for i in items}
    for t in tl:
        t["urls"] = [u for u in t.get("urls", []) if u in allowed][:4]
    tl = [t for t in tl if t["urls"]]
    data = {"made": datetime.date.today().isoformat(), "ai": ai.last_model, "topics": tl}
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    json.dump(data, open(os.path.join(ROOT, "data", "topics.json"), "w"), indent=1, ensure_ascii=False)
    return data


def gather(name, product, max_pages=24):
    """Long videos explain exactly how they did it, so look for the process too: tools, stack, marketing, first
    customers, mistakes - ideally in the person's own words (blog, newsletter, podcast transcripts)."""
    queries = [f"{name} {product} story", f"{name} interview", f"{product} revenue", f"{name} {product} how I built",
               f"{name} indie hackers", f"{product} founder {name} podcast", f"{name} tech stack tools",
               f"{product} how we got our first customers", f"{name} {product} marketing growth",
               f"{name} lessons mistakes {product}", f"{name} blog {product} launch", f"{product} pricing history"]
    urls, pages = [], {}
    for q in queries:
        urls += [r["url"] for r in search.search(q, 6)]
        time.sleep(2)
    urls += [h["url"] for h in search.hn(f"{product}", 6)] + [h["url"] for h in search.hn(f"{name}", 6)]
    try:  # the AI's own memory of good sources; every page is downloaded and checked below, so wrong guesses drop out
        sug = ai.generate(f"List up to 12 web pages (full URLs) with interviews, blog posts or articles about {name} and "
                          f"{product}: their own blog or newsletter, Indie Hackers, Starter Story, podcasts with "
                          "transcripts, news. Only pages you are confident exist. Return JSON {\"urls\": [..]}",
                          want_json=True, max_tokens=1500)
        urls += [u for u in sug.get("urls", []) if isinstance(u, str) and u.startswith("http")]
    except Exception as e:
        print(f"[research] url suggestions: {e}", flush=True)
    seen = []
    for u in urls:
        if u not in seen and not re.search(r"youtube\.com|twitter\.com|x\.com|facebook|instagram|tiktok|linkedin", u):
            seen.append(u)
    key = [w.lower() for w in (name.split()[-1], product.split()[0])]
    for u in seen:
        if len(pages) >= max_pages:
            break
        t = search.read(u)
        if len(t) > 800 and any(k in t.lower() for k in key):
            pages[u] = t
        time.sleep(1)
    w = search.wiki(name) or search.wiki(product)
    if w:
        pages[f"https://en.wikipedia.org/wiki/{(name if search.wiki(name) else product).replace(' ', '_')}"] = w
    return pages


def extract(name, product, url, text, chunk=14000):
    """Long pages are read in pieces of about 14,000 characters, so every free AI can take the request (Groq and
    GitHub Models accept about 8,000 tokens per request). Up to 3 pieces per page (the useful part is usually early)."""
    out = []
    pieces = [text[i:i + chunk] for i in range(0, min(len(text), chunk * 3), chunk)] or [text]
    keys = [k.lower() for k in (name.split()[-1], product.split()[0]) if len(k) > 2]
    # pieces that never mention the person or the product rarely hold their story: skip them (saves free quota)
    pieces = [p for i, p in enumerate(pieces) if i == 0 or any(k in p.lower() for k in keys)]
    for n, piece in enumerate(pieces):
        out += _extract(name, product, url + (f" (part {n + 1})" if len(pieces) > 1 else ""), piece)
    return out


def _extract(name, product, url, text):
    prompt = (
        f"Below is the text of a web page about {name} and {product}. List every useful fact for telling their "
        "story in time order: background, jobs, earlier projects, money situation before, low points, decisions, "
        "dates, and above all THE PROCESS: each step they took in order, which tools and services they used and "
        "for what, how long things took, what they cost, how they learned, how they found the first users "
        "(channels, posts, communities), pricing and changes to it, what failed and what they changed, revenue and "
        "user numbers with dates, setbacks, team size, how they work now, and short memorable things they said.\n"
        "Rules: copy an EXACT sentence or phrase from the page as 'quote' (at most 40 words, no changes at all). "
        "Never add facts that are not on the page. Mark self_reported=true when the number comes from the person.\n"
        "Return JSON: {\"claims\": [{\"claim\" (short, in your words), \"quote\", \"date\" (YYYY or YYYY-MM if "
        "known, else \"\"), \"kind\" (event|number|tool|step|channel|cost|quote|background), \"self_reported\" (true/false)}]}\n\n"
        f"PAGE ({url}):\n{text}")
    try:
        r = ai.generate(prompt, want_json=True, max_tokens=3000)
        return r.get("claims", []) if isinstance(r, dict) else []
    except ai.AIUnavailable:
        raise
    except Exception as e:
        print(f"[research] extract {url[:60]}: {e}", flush=True)
        return []


def rate_sources(name, urls):
    """primary = the person's own words (their blog, newsletter, posts, interviews with them);
    reputable = established outlets and well-known founder interview sites; aggregator = everything else
    (content farms and AI-written case studies, which often get numbers wrong)."""
    try:
        r = ai.generate(f"Rate each source about {name}. primary = written or said by {name} (own blog, newsletter, "
                        "social posts, a direct interview or podcast with them). reputable = established news or "
                        "well-known founder-interview sites (e.g. Indie Hackers, Starter Story, TechCrunch, podcasts). "
                        "aggregator = anything else, including generic 'case study' or 'how much does X make' sites. "
                        "Return JSON {\"tiers\": {url: tier}}.\n" + "\n".join(urls), want_json=True, max_tokens=3000)
        return {u: t for u, t in r.get("tiers", {}).items() if t in ("primary", "reputable", "aggregator")}
    except Exception as e:
        print(f"[research] source rating: {e}", flush=True)
        return {}


def corroborate(claims):
    """A claim is 'strong' if its source is primary or reputable, or the same number is reported by another site."""
    def nums(c):
        return set(re.findall(r"\d[\d,.]*", c["quote"])) - {"1", "2", "3"}
    from urllib.parse import urlparse
    by_num = {}
    for c in claims:
        for n in nums(c):
            by_num.setdefault(n, set()).add(urlparse(c["url"]).netloc)
    for c in claims:
        c["strong"] = c["source"] in ("primary", "reputable") or any(len(by_num.get(n, ())) >= 2 for n in nums(c))


def dossier(name, product, slug):
    """Pages read and facts extracted are saved as they go (research_progress.json), so when the free AIs run out
    the next try continues with the pages not yet done instead of starting over."""
    d = os.path.join(ROOT, "episodes", slug)
    os.makedirs(d, exist_ok=True)
    prog_p = os.path.join(d, "research_progress.json")
    prog = json.load(open(prog_p, encoding="utf-8")) if os.path.exists(prog_p) else {}
    if prog.get("who") != [name, product]:
        prog = {"who": [name, product]}
    if not prog.get("pages"):
        prog["pages"] = gather(name, product)
        json.dump(prog, open(prog_p, "w", encoding="utf-8"), ensure_ascii=False)
    pages = prog["pages"]
    print(f"[research] read {len(pages)} pages", flush=True)
    done = prog.setdefault("done", {})  # url -> [claims verified on that page, rejected count]
    for url, text in pages.items():
        if url in done:
            continue
        nt = norm(text)
        got, rej = [], 0
        for c in extract(name, product, url, text):
            q = norm(c.get("quote", ""))
            if len(q) >= 12 and q in nt:
                c["url"] = url
                got.append(c)
            else:
                rej += 1
        done[url] = [got, rej]
        json.dump(prog, open(prog_p, "w", encoding="utf-8"), ensure_ascii=False)
        time.sleep(3)
    claims = [c for url in pages for c in done.get(url, [[], 0])[0]]
    rejected = sum(done.get(url, [[], 0])[1] for url in pages)
    tiers = rate_sources(name, list(pages))
    for i, c in enumerate(claims, 1):
        c["id"] = f"C{i:03d}"
        c["source"] = tiers.get(c["url"], "aggregator")
    corroborate(claims)
    out = {"subject": name, "product": product, "made": datetime.date.today().isoformat(), "ai": ai.last_model,
           "pages": list(pages), "claims": claims, "rejected_unverified": rejected}
    json.dump(out, open(os.path.join(d, "research.json"), "w"), indent=1, ensure_ascii=False)
    print(f"[research] {len(claims)} verified claims, {rejected} dropped (quote not found on the page)", flush=True)
    return out


if __name__ == "__main__":
    if sys.argv[1] == "topics":
        r = topics()
        for t in r["topics"]:
            print(f"- {t['name']} ({t['product']}): {t['hook']}")
    else:
        dossier(*sys.argv[2:5])
