"""Check which free AI models answer, and whether Google search and pictures work (prints results only)."""
import json
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import ai  # noqa: E402

for kind in ("gemini", "groq", "openrouter"):
    print(f"{kind} candidates:", ai.models(kind))
    for m in list(ai.models(kind)):
        saved = dict(ai._live)
        ai._live.update({k: ([m] if k == kind else []) for k in ("gemini", "groq", "openrouter")})
        try:
            r = ai.generate('Reply with JSON {"ok": true}', want_json=True, max_tokens=200, retries=0)
            print(f"  {kind}:{m}: OK {r}")
        except Exception as e:
            print(f"  {kind}:{m}: FAILED {e}")
        ai._live.clear()
        ai._live.update(saved)
try:
    t = ai.generate("Who is Tony Dinh, the indie hacker behind TypingMind? One sentence.", search=True, max_tokens=200)
    print("search: OK", t[:150].replace("\n", " "), "| sources:", len(ai.last_sources))
except Exception as e:
    print("search: FAILED", e)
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
if r:
    t = S.read(r[0]["url"])
    print("read page:", "OK" if len(t) > 500 else "THIN", len(t), t[:120].replace(chr(10), " "))
