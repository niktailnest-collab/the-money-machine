"""Debug: which free search routes work from GitHub's machines (prints results only)."""
import json
import os
import sys
import traceback
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import search as S  # noqa: E402

Q = "Tony Dinh TypingMind revenue"


def show(name, fn):
    try:
        r = fn()
        print(f"== {name}: {len(r)}")
        for x in r[:5]:
            print("   ", x.get("title", "")[:60], "|", x.get("url", "")[:90])
    except Exception as e:
        print(f"== {name}: FAILED {type(e).__name__} {str(e)[:200]}")


def raw(url, headers=None):
    req = urllib.request.Request(url, headers={**S.UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, r.read(400000).decode("utf-8", "ignore")


for name, url in [("ddg html", "https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(Q)),
                  ("ddg lite", "https://lite.duckduckgo.com/lite/?q=" + urllib.parse.quote(Q)),
                  ("bing", "https://www.bing.com/search?q=" + urllib.parse.quote(Q) + "&setlang=en&cc=US"),
                  ("mojeek", "https://www.mojeek.com/search?q=" + urllib.parse.quote(Q)),
                  ("wiki api", "https://en.wikipedia.org/w/api.php?action=query&prop=extracts&explaintext=1&format=json&titles=Pieter_Levels")]:
    try:
        st, body = raw(url, {"User-Agent": "MoneyMachinesResearch/1.0 (github.com/niktailnest-collab)"} if "wiki" in url else None)
        print(f"-- {name}: HTTP {st}, {len(body)} chars, has 'typingmind': {'typingmind' in body.lower()}, "
              f"captcha/anomaly: {any(k in body.lower() for k in ('captcha', 'anomaly', 'unusual traffic'))}")
    except Exception as e:
        print(f"-- {name}: FAILED {type(e).__name__} {str(e)[:150]}")

show("search()", lambda: S.search(Q))
show("bing direct", lambda: S._bing(Q, 8))
st, body = raw("https://www.bing.com/search?q=" + urllib.parse.quote(Q) + "&setlang=en&cc=US")
i = body.find('class="b_algo"')
print("first b_algo:", body[i:i + 600].replace("\n", " "))
show("hn", lambda: S.hn("TypingMind"))
k = os.environ.get("GROQ_API_KEY")
if k:
    for model in ("groq/compound-mini", "groq/compound"):
        try:
            body = json.dumps({"model": model, "messages": [{"role": "user", "content":
                   "Search the web: how did Tony Dinh build TypingMind and how much revenue did it make? "
                   "List 5 source URLs."}]}).encode()
            req = urllib.request.Request("https://api.groq.com/openai/v1/chat/completions", data=body,
                                         headers={"Authorization": f"Bearer {k}", "Content-Type": "application/json",
                                                  "User-Agent": "money-machines/1.0"})
            r = json.loads(urllib.request.urlopen(req, timeout=120).read())
            msg = r["choices"][0]["message"]
            tools = msg.get("executed_tools") or []
            print(f"== groq {model}: OK, tools used {len(tools)}")
            for t in tools[:2]:
                res = t.get("search_results", {}).get("results", []) if isinstance(t.get("search_results"), dict) else []
                for x in res[:6]:
                    print("    ", x.get("title", "")[:60], "|", x.get("url", "")[:90])
            print("   answer:", msg.get("content", "")[:300].replace("\n", " "))
        except urllib.error.HTTPError as e:
            print(f"== groq {model}: HTTP {e.code} {e.read()[:200]}")
        except Exception:
            traceback.print_exc()
