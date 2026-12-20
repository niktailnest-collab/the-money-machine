"""Check which free AI models answer, and whether Google search and pictures work (prints results only)."""
import json
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import ai  # noqa: E402

KINDS = ("gemini", "mistral", "groq", "github", "openrouter", "nvidia", "cloudflare", "cohere")
ONLY = [k for k in sys.argv[1:] if k in KINDS]
WATCH = [a.split(":", 1)[1] for a in sys.argv[1:] if a.startswith("watch:")]
if WATCH:  # test the video watcher (studio/watcher.py) on public videos
    from studio import watcher
    for vid in WATCH:
        short = vid.endswith("!short")
        n = watcher.watch(vid.replace("!short", ""), short=short)
        print(f"watch {vid}: {'OK' if n else 'FAILED'} {json.dumps(n)[:900] if n else ''}")
    sys.exit(0)
for kind in ONLY or KINDS:
    print(f"{kind} candidates:", ai.models(kind))
    for m in list(ai.models(kind))[:4]:
        saved = dict(ai._live)
        ai._live.update({k: ([m] if k == kind else []) for k in KINDS})
        try:
            r = ai.generate('Reply with JSON {"ok": true}', want_json=True, max_tokens=200, retries=0)
            print(f"  {kind}:{m}: OK {r}")
        except Exception as e:
            print(f"  {kind}:{m}: FAILED {e}")
        ai._live.clear()
        ai._live.update(saved)
if ONLY:
    sys.exit(0)
try:
    png = urllib.request.urlopen(urllib.request.Request(
        "https://raw.githubusercontent.com/niktailnest-collab/the-money-machine/main/char_bank/tony.png",
        headers=ai.UA)).read()
    t = ai.generate("Describe this picture in 10 words.", images=[png], max_tokens=60)
    print("pictures: OK", t.strip()[:120])
except Exception as e:
    print("pictures: FAILED", e)

from studio import search as S  # noqa: E402
r = S.search("Tony Dinh TypingMind revenue")
print("web search:", "OK" if r else "FAILED", len(r), [x["url"][:60] for x in r[:3]])
h = S.hn("TypingMind")
print("hacker news:", "OK" if h else "FAILED", len(h), [x["title"][:50] for x in h[:2]])
w = S.wiki("Pieter Levels")
print("wikipedia:", "OK" if w else "FAILED", len(w))
for x in r[:4]:
    t = S.read(x["url"])
    print("read page:", "OK" if len(t) > 500 else "THIN", len(t), x["url"][:70])
