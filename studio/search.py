"""Free web search and page reading for research (no API keys, no paid search).

search(query, n)  -> [{"title", "url", "snippet"}]   DuckDuckGo's HTML page, then Bing's, as fallbacks
hn(query, n)      -> Hacker News stories and comments via the free Algolia API (great for indie founders)
wiki(title)       -> plain text of a Wikipedia article
read(url)         -> readable text of a web page (scripts, menus and footers stripped), or "" if it can't be read
"""
import base64
import html
import json
import re
import time
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36",
      "Accept-Language": "en-US,en;q=0.9"}


def _get(url, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read(3_000_000)
        enc = r.headers.get_content_charset() or "utf-8"
    return raw.decode(enc, "ignore")


def _strip(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def _ddg(query, n):
    page = _get("https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": query}))
    out = []
    for m in re.finditer(r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>.*?'
                         r'class="result__snippet"[^>]*>(.*?)</a>', page, re.S):
        url = m.group(1)
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        if "uddg" in q:
            url = q["uddg"][0]
        if "duckduckgo.com/y.js" in url:  # ads
            continue
        out.append({"title": _strip(m.group(2)), "url": url, "snippet": _strip(m.group(3))})
    return out[:n]


def _bing(query, n):
    page = _get("https://www.bing.com/search?" + urllib.parse.urlencode({"q": query, "setlang": "en", "cc": "US"}))
    out = []
    for chunk in page.split('<li class="b_algo"')[1:]:
        m = re.search(r'<h2[^>]*>\s*<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', chunk, re.S)
        if not m:
            continue
        url = html.unescape(m.group(1))
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        if "bing.com/ck/" in url and "u" in q:  # Bing wraps results: u=a1<base64url of the real address>
            enc = q["u"][0][2:]
            try:
                url = base64.urlsafe_b64decode(enc + "=" * (-len(enc) % 4)).decode()
            except Exception:
                continue
        sn = re.search(r"<p[^>]*>(.*?)</p>", chunk, re.S)
        out.append({"title": _strip(m.group(2)), "url": url, "snippet": _strip(sn.group(1)) if sn else ""})
    return out[:n]


def search(query, n=8):
    for engine in (_bing, _ddg):  # DuckDuckGo shows a captcha to GitHub's machines
        try:
            r = engine(query, n)
            if r:
                return r
        except Exception as e:
            print(f"[search] {engine.__name__}: {type(e).__name__}", flush=True)
        time.sleep(2)
    return []


def hn(query, n=10, kind="story"):
    url = "https://hn.algolia.com/api/v1/search?" + urllib.parse.urlencode({"query": query, "tags": kind,
                                                                           "hitsPerPage": n})
    try:
        hits = json.loads(_get(url))["hits"]
    except Exception as e:
        print(f"[search] hn: {type(e).__name__}", flush=True)
        return []
    return [{"title": h.get("title") or (h.get("comment_text") or "")[:80], "url": h.get("url") or
             f"https://news.ycombinator.com/item?id={h['objectID']}", "points": h.get("points"),
             "date": h.get("created_at", "")[:10]} for h in hits]


def wiki(title):
    url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
        {"action": "query", "prop": "extracts", "explaintext": 1, "format": "json", "titles": title, "redirects": 1})
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "MoneyMachinesResearch/1.0 (github.com/niktailnest-collab)"})
        pages = json.loads(urllib.request.urlopen(req, timeout=30).read())["query"]["pages"]
        return next(iter(pages.values())).get("extract", "")
    except Exception:
        return ""


def read(url, limit=60000):
    """Readable text of a page. Keeps paragraphs, list items and headings; drops menus, scripts and footers."""
    try:
        page = _get(url)
    except Exception as e:
        print(f"[search] read {url[:60]}: {type(e).__name__}", flush=True)
        return ""
    page = re.sub(r"<(script|style|nav|footer|header|aside|form|noscript|svg)[^>]*>.*?</\1>", " ", page, flags=re.S | re.I)
    main = re.search(r"<(article|main)[^>]*>(.*?)</\1>", page, re.S | re.I)
    body = main.group(2) if main and len(main.group(2)) > 2000 else page
    blocks = re.findall(r"<(p|li|h1|h2|h3|h4|blockquote|td)[^>]*>(.*?)</\1>", body, re.S | re.I)
    lines = [re.sub(r"\s+", " ", _strip(b[1])) for b in blocks]
    text = "\n".join(ln for ln in lines if len(ln) > 25)
    return text[:limit]
