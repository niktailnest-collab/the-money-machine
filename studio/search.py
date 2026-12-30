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
    page = _get("https://www.bing.com/search?q=" + urllib.parse.quote(query) + "&setlang=en&cc=US&form=QBLH")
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


def _tavily(query, n):
    """Tavily search API: free (1,000 credits a month with TAVILY_API_KEY, or rate-limited keyless access)."""
    import os
    hdr = {"Content-Type": "application/json", "User-Agent": "money-machines/1.0"}
    key = os.environ.get("TAVILY_API_KEY")
    hdr.update({"Authorization": f"Bearer {key}"} if key else {"X-Tavily-Access-Mode": "keyless"})
    body = json.dumps({"query": query, "max_results": n, "search_depth": "basic"}).encode()
    req = urllib.request.Request("https://api.tavily.com/search", data=body, headers=hdr)
    r = json.loads(urllib.request.urlopen(req, timeout=60).read())
    return [{"title": x.get("title", ""), "url": x["url"], "snippet": (x.get("content") or "")[:300]}
            for x in r.get("results", [])]


PRESS = ("cnbc.com", "techcrunch.com", "theverge.com", "wired.com", "fortune.com", "businessinsider.com", "bbc.com", "bbc.co.uk", "theguardian.com", "apnews.com", "reuters.com",
         "axios.com", "cnn.com", "npr.org", "arstechnica.com", "forbes.com", "fastcompany.com", "inc.com", "economist.com", "ft.com", "bloomberg.com", "wsj.com", "nytimes.com",
         "theinformation.com", "semafor.com", "venturebeat.com", "theregister.com", "engadget.com", "nbcnews.com", "cbsnews.com", "abcnews.go.com", "finance.yahoo.com", "marketwatch.com",
         "investopedia.com", "qz.com", "sherwood.news", "theatlantic.com", "time.com", "pbs.org", "sec.gov", "tomshardware.com", "geekwire.com", "restofworld.org", "technologyreview.com")


def news(query, n=8, days=540):
    """What serious outlets wrote, with the day it was published: [{"title", "url", "date", "snippet", "text"}]. For subjects the press follows (30 Dec 2026)."""
    import datetime
    import os
    hdr = {"Content-Type": "application/json", "User-Agent": "money-machines/1.0"}
    key = os.environ.get("TAVILY_API_KEY")
    hdr.update({"Authorization": f"Bearer {key}"} if key else {"X-Tavily-Access-Mode": "keyless"})
    since = (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
    for more in ({"topic": "news", "start_date": since}, {"start_date": since}, {}):
        try:
            body = json.dumps({"query": query, "max_results": n, "search_depth": "basic", "include_domains": list(PRESS), "include_raw_content": True, **more}).encode()
            r = json.loads(urllib.request.urlopen(urllib.request.Request("https://api.tavily.com/search", data=body, headers=hdr), timeout=90).read())
        except Exception as e:  # noqa: BLE001
            print(f"[search] news: {type(e).__name__} {str(e)[:80]}", flush=True)
            time.sleep(2)
            continue
        out = []
        for x in r.get("results", []):
            d = str(x.get("published_date") or "")
            if d and not re.match(r"20\d\d-", d):
                try:
                    import email.utils
                    d = email.utils.parsedate_to_datetime(d).date().isoformat()
                except (TypeError, ValueError):
                    d = ""
            out.append(dict(title=x.get("title", ""), url=x["url"], date=d[:10], snippet=(x.get("content") or "")[:400], text=x.get("raw_content") or ""))
        if out:
            return out
    return [dict(x, date="", text="") for x in search(query, n) if any(p in x["url"] for p in PRESS)]


def search(query, n=8):
    for engine in (_tavily, _bing, _ddg):  # Bing and DuckDuckGo degrade or block GitHub's machines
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
    """Readable text of a page: direct download first, then the free Jina reader (renders script-heavy pages)."""
    t = _read_direct(url, limit)
    if len(t) < 800:
        try:
            j = _get("https://r.jina.ai/" + url, timeout=60)
            j = "\n".join(ln for ln in j.split("\n") if len(ln.strip()) > 25 and not ln.startswith(("![", "[!")))
            if len(j) > len(t):
                t = j[:limit]
        except Exception as e:
            print(f"[search] jina {url[:60]}: {type(e).__name__}", flush=True)
    return t


PUBLISHED = {}  # url -> the day the page itself says it was published (its own markup, never a guess)
STAMP = re.compile(r'"datePublished"\s*:\s*"(20\d\d-\d\d-\d\d)|(?:article:published_time|datePublished|parsely-pub-date|pubdate)"[^>]{0,60}content="(20\d\d-\d\d-\d\d)|<time[^>]+datetime="(20\d\d-\d\d-\d\d)', re.I)


def _read_direct(url, limit):
    try:
        page = _get(url)
    except Exception as e:
        print(f"[search] read {url[:60]}: {type(e).__name__}", flush=True)
        return ""
    m = STAMP.search(page)
    if m:
        PUBLISHED[url] = next(x for x in m.groups() if x)
    page = re.sub(r"<(script|style|nav|footer|header|aside|form|noscript|svg)[^>]*>.*?</\1>", " ", page, flags=re.S | re.I)
    main = re.search(r"<(article|main)[^>]*>(.*?)</\1>", page, re.S | re.I)
    body = main.group(2) if main and len(main.group(2)) > 2000 else page
    blocks = re.findall(r"<(p|li|h1|h2|h3|h4|blockquote|td)[^>]*>(.*?)</\1>", body, re.S | re.I)
    lines = [re.sub(r"\s+", " ", _strip(b[1])) for b in blocks]
    text = "\n".join(ln for ln in lines if len(ln) > 25)
    return text[:limit]


def links(url):
    """[(absolute url, anchor text)] of the links on a page that stay on the same site (for crawling a founder's own
    blog / newsletter archive)."""
    try:
        page = _get(url)
    except Exception as e:
        print(f"[search] links {url[:60]}: {type(e).__name__}", flush=True)
        return []
    host = urllib.parse.urlparse(url).netloc.replace("www.", "")
    out, seen = [], set()
    for href, txt in re.findall(r'<a\s[^>]*href="([^"#]+)"[^>]*>(.*?)</a>', page, re.S | re.I):
        u = urllib.parse.urljoin(url, html.unescape(href)).split("?")[0].rstrip("/")
        if urllib.parse.urlparse(u).netloc.replace("www.", "") != host or u in seen:
            continue
        if re.search(r"\.(png|jpe?g|gif|svg|webp|pdf|zip|mp3|mp4|css|js|xml)$|/(tag|tags|category|author|page)/|"
                     r"/(login|signup|subscribe|privacy|terms|cart|search)\b", u, re.I):
            continue
        seen.add(u)
        out.append((u, re.sub(r"\s+", " ", _strip(txt))[:120]))
    return out


def sitemap(root):
    """Page urls from <root>/sitemap.xml (and one level of nested sitemaps)."""
    urls = []
    for sm in (root.rstrip("/") + "/sitemap.xml",):
        try:
            x = _get(sm)
        except Exception:
            continue
        locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", x)
        for loc in locs[:20]:
            if loc.endswith(".xml"):
                try:
                    urls += re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", _get(loc))
                except Exception:
                    pass
            else:
                urls.append(loc)
    return urls[:2000]


def hn_authors(query, n=20):
    """Usernames that posted stories matching the query (finds a founder's HN account from their product name)."""
    url = "https://hn.algolia.com/api/v1/search?" + urllib.parse.urlencode({"query": query, "tags": "story",
                                                                           "hitsPerPage": n})
    try:
        return [h.get("author") for h in json.loads(_get(url))["hits"] if h.get("author")]
    except Exception:
        return []


def hn_by(user, query="", n=60):
    """A person's own Hacker News comments and stories (first-person, dated): [{"date", "text", "url"}]."""
    out = []
    for tag in ("comment", "story"):
        url = "https://hn.algolia.com/api/v1/search?" + urllib.parse.urlencode(
            {"query": query, "tags": f"{tag},author_{user}", "hitsPerPage": n})
        try:
            for h in json.loads(_get(url))["hits"]:
                t = _strip(h.get("comment_text") or h.get("story_text") or h.get("title") or "")
                if len(t) > 60 or tag == "story":
                    out.append({"date": h.get("created_at", "")[:10], "text": t,
                                "url": f"https://news.ycombinator.com/item?id={h['objectID']}"})
        except Exception as e:
            print(f"[search] hn_by {user}: {type(e).__name__}", flush=True)
    return out


def podcasts(query, n=10):
    """Podcast episodes (Apple's free directory, no key): [{"title", "show", "about", "date", "minutes", "url", "audio"}]. An hour of somebody
    explaining in his own words how he did it is the best source there is, and YouTube doesn't give its transcripts to GitHub's machines."""
    try:
        r = json.loads(_get("https://itunes.apple.com/search?" + urllib.parse.urlencode({"media": "podcast", "entity": "podcastEpisode", "limit": n, "term": query})))
    except Exception as e:
        print(f"[search] podcasts: {type(e).__name__}", flush=True)
        return []
    return [{"title": x.get("trackName") or "", "show": x.get("collectionName") or "", "about": _strip(x.get("description") or x.get("shortDescription") or "")[:3000],
             "date": (x.get("releaseDate") or "")[:10], "minutes": round((x.get("trackTimeMillis") or 0) / 60000), "url": (x.get("trackViewUrl") or "").split("&uo=")[0], "audio": x.get("episodeUrl") or ""}
            for x in r.get("results", []) if x.get("trackName")]


def listen(audio, minutes=100):
    """The spoken words of a podcast episode, written down by Whisper on Groq (free: 8 hours of sound a day). "" when it can't be had."""
    import os
    import shutil
    import subprocess
    import tempfile
    key = os.environ.get("GROQ_API_KEY")
    ff = shutil.which("ffmpeg")
    if not ff:
        try:
            import imageio_ffmpeg
            ff = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            ff = None
    if not key or not ff or not str(audio).startswith("http"):
        return ""
    d = tempfile.mkdtemp()
    try:
        with urllib.request.urlopen(urllib.request.Request(audio, headers={"User-Agent": "MoneyMachinesPodcast/1.0 (podcast player; +https://github.com/niktailnest-collab/the-money-machine)", "Accept": "audio/*,*/*"}), timeout=120) as r, open(f"{d}/a", "wb") as f:
            left = 260_000_000
            while left > 0 and (b := r.read(1 << 20)):
                f.write(b)
                left -= len(b)
        subprocess.run([ff, "-v", "error", "-i", f"{d}/a", "-t", str(minutes * 60), "-ac", "1", "-ar", "16000", "-b:a", "32k", "-f", "segment", "-segment_time", "1200", f"{d}/p%02d.mp3"], timeout=1200, check=True)
        out = []
        for p in sorted(x for x in os.listdir(d) if x.endswith(".mp3")):
            t = _whisper(open(f"{d}/{p}", "rb").read(), key)
            if not t:
                break  # (what was heard so far is still worth reading)
            out.append(t)
        return " ".join(out)
    except Exception as e:
        print(f"[search] listen {audio.split('?')[0][:90]}: {type(e).__name__} {getattr(e, 'code', '')} {str(getattr(e, 'url', '') or '').split('?')[0][:90]}", flush=True)
        return ""
    finally:
        shutil.rmtree(d, ignore_errors=True)


def _whisper(sound, key):
    line = "----moneymachines"
    body = b"".join(f'--{line}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in (("model", "whisper-large-v3-turbo"), ("response_format", "json"), ("temperature", "0")))
    body += f'--{line}\r\nContent-Disposition: form-data; name="file"; filename="a.mp3"\r\nContent-Type: audio/mpeg\r\n\r\n'.encode() + sound + f"\r\n--{line}--\r\n".encode()
    for k in range(4):
        try:
            req = urllib.request.Request("https://api.groq.com/openai/v1/audio/transcriptions", data=body,
                                         headers={"Authorization": f"Bearer {key}", "Content-Type": f"multipart/form-data; boundary={line}", "User-Agent": "money-machines/1.0"})
            return json.loads(urllib.request.urlopen(req, timeout=300).read()).get("text", "").strip()
        except Exception as e:
            code = getattr(e, "code", 0)
            print(f"[search] whisper: {type(e).__name__} {code}", flush=True)
            if code != 429 and code < 500 and code:
                return ""
            time.sleep(min(300, float((getattr(e, "headers", None) or {}).get("retry-after") or 30 * (k + 1))))
    return ""


def yt_transcript(url):
    """Spoken words of a YouTube interview (needs the youtube-transcript-api package; '' if unavailable)."""
    m = re.search(r"(?:v=|youtu\.be/|/shorts/)([\w-]{11})", url)
    if not m:
        return ""
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        api = YouTubeTranscriptApi()
        parts = api.fetch(m.group(1), languages=["en"])
        return " ".join(getattr(p, "text", "") for p in parts)
    except Exception as e:
        print(f"[search] transcript {m.group(1)}: {type(e).__name__}", flush=True)
        return ""
