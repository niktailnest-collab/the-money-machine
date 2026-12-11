"""Debug: which free search routes work from GitHub's machines (prints results only)."""
import json
import os
import re
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import search as S  # noqa: E402

Q = "Tony Dinh TypingMind revenue"


def get(url, headers=None, data=None):
    req = urllib.request.Request(url, headers={**S.UA, **(headers or {})}, data=data)
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read(600000).decode("utf-8", "ignore")


def titles(body, pat):
    return [re.sub(r"<[^>]+>", "", t)[:70] for t in re.findall(pat, body, re.S)[:5]]


tests = {
    "tavily": lambda: [x["title"][:60] + " | " + x["url"][:60] for x in S._tavily(Q, 6)],
    "read via jina": lambda: [str(len(S.read("https://www.indiehackers.com/post/BX5ZtCp7Z4krbLue6qtJ")))],
    "bing mkt+cookie": lambda: titles(get("https://www.bing.com/search?q=" + urllib.parse.quote(Q) + "&mkt=en-US",
                                          {"Cookie": "SRCHHPGUSR=ADLT=OFF&NRSLT=10; _EDGE_CD=m=en-us"}), r"<h2[^>]*><a[^>]*>(.*?)</a>"),
    "bing quoted": lambda: titles(get("https://www.bing.com/search?q=" + urllib.parse.quote('"Tony Dinh" TypingMind')),
                                  r"<h2[^>]*><a[^>]*>(.*?)</a>"),
    "reddit search": lambda: [c["data"]["title"][:70] for c in json.loads(get(
        "https://www.reddit.com/search.json?q=" + urllib.parse.quote("TypingMind revenue") + "&limit=5",
        {"User-Agent": "MoneyMachinesResearch/1.0"}))["data"]["children"]],
    "wikipedia search": lambda: [x["title"] for x in json.loads(get(
        "https://en.wikipedia.org/w/api.php?action=query&list=search&format=json&srsearch=" + urllib.parse.quote("indie hacker AI startup"),
        {"User-Agent": "MoneyMachinesResearch/1.0 (github.com/niktailnest-collab)"}))["query"]["search"][:5]],
    "jina reader": lambda: [get("https://r.jina.ai/https://news.tonydinh.com/p/500k-milestone-my-reflections-after")[:150]],
    "yahoo": lambda: titles(get("https://search.yahoo.com/search?p=" + urllib.parse.quote(Q)), r'<h3[^>]*>(.*?)</h3>'),
    "startpage": lambda: titles(get("https://www.startpage.com/do/search?q=" + urllib.parse.quote(Q)), r'class="result-title[^"]*"[^>]*>(.*?)<'),
    "brave": lambda: titles(get("https://search.brave.com/search?q=" + urllib.parse.quote(Q)), r'class="title[^"]*"[^>]*>(.*?)<'),
}
for name, fn in tests.items():
    try:
        r = fn()
        print(f"== {name}: {len(r)} | " + " || ".join(r))
    except Exception as e:
        print(f"== {name}: FAILED {type(e).__name__} {str(e)[:120]}")

k = os.environ.get("GEMINI_API_KEY")
for model in ("gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-3-flash-preview"):
    try:
        body = json.dumps({"contents": [{"parts": [{"text": "Who is Tony Dinh of TypingMind? One sentence."}]}],
                           "tools": [{"google_search": {}}]}).encode()
        r = json.loads(get(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                           {"x-goog-api-key": k, "Content-Type": "application/json"}, body))
        gm = r["candidates"][0].get("groundingMetadata", {})
        print(f"== gemini search {model}: OK, {len(gm.get('groundingChunks', []))} sources")
    except urllib.error.HTTPError as e:
        print(f"== gemini search {model}: HTTP {e.code} {e.read()[:150]}")
