"""Check which free AI models answer, and whether Google search and pictures work (prints results only)."""
import json
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import ai  # noqa: E402

g = os.environ.get("GEMINI_API_KEY")
if g:
    req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
                                 headers={"x-goog-api-key": g, **ai.UA})
    ms = json.loads(urllib.request.urlopen(req).read())["models"]
    names = [m["name"].split("/")[1] for m in ms if "generateContent" in m.get("supportedGenerationMethods", [])]
    print("Gemini models:", ", ".join(n for n in names if "flash" in n or "pro" in n))
for kind in ("gemini", "groq", "openrouter"):
    for m in ai.MODELS[kind]:
        saved = ai.MODELS.copy()
        ai.MODELS.update({k: ([m] if k == kind else []) for k in ("gemini", "groq", "openrouter")})
        try:
            r = ai.generate('Reply with JSON {"ok": true}', want_json=True, max_tokens=50, retries=0)
            print(f"{kind}:{m}: OK {r}")
        except Exception as e:
            print(f"{kind}:{m}: FAILED {e}")
        ai.MODELS.update(saved)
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
