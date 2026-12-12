"""Official app material for tool Shorts: only when the maker's own published terms allow it.

python studio/press_kit.py "<tool>" <slug>   -> episodes/<slug>/media/ (files) + media/media.json (what, where from,
                                                the exact permission sentence, and whether it may be used)

How it decides (strict on purpose, because it's someone else's material):
  1. Find the maker's own press / brand / media-kit pages (searched, then read).
  2. The AI lists the downloadable files there (logos, product screenshots, demo videos) AND copies the exact
     sentence that says how they may be used. The sentence must really be on the page (checked like every fact).
  3. "allowed" only when that sentence permits use by media, press, creators, reviews or editorial content, without
     asking first. Anything that requires written approval, forbids commercial or video use, or says nothing about
     usage is NOT used. Logos are additionally only used as published (no changes), as brand pages require.
  4. Files are downloaded only from the maker's own domain (or its official CDN named on that page), images up to
     8 MB and videos up to 25 MB, and credited on screen ("Source: <maker> press kit").
YouTube videos are never downloaded (against YouTube's terms), even official ones.
The owner sees the permission sentence with the Short's script; anything doubtful stays out.
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import ai, search  # noqa: E402
from studio.research import norm  # noqa: E402

ASK = """This page belongs to (or is about) {tool}. List (1) every downloadable media file on it that shows the product:
logo files, product screenshots, demo videos (direct file links only, not YouTube/Vimeo pages), and (2) the EXACT
sentence(s) from the page that say how these files may be used (copy them exactly, max 60 words).
Decide "permission":
- "media_use_ok" ONLY if the page says press, media, journalists, creators, reviewers or editorial/content use may use
  them without asking first;
- "ask_first" if written approval or contact is required;
- "restricted" if it forbids commercial, video, or modified use for our case (a YouTube video about the tool);
- "none" if the page says nothing about usage.
Return JSON {{"owner": "company name", "official_domain": "...", "terms_quote": "...", "permission": "...",
"files": [{{"url": "...", "kind": "logo|screenshot|video", "what": "short description"}}]}}
PAGE ({url}):
{text}"""


def find_pages(tool):
    qs = [f"{tool} press kit", f"{tool} brand assets", f"{tool} media kit", f"{tool} brand guidelines logo",
          f"{tool} newsroom press"]
    urls = []
    for q in qs:
        urls += [r["url"] for r in search.search(q, 5)]
        time.sleep(1)
    return [u for u in dict.fromkeys(urls) if not re.search(r"youtube|twitter|x\.com|facebook|instagram|reddit|"
                                                            r"wikipedia|seeklogo|logowik|brandfetch|worldvectorlogo", u)]


def download(url, path, limit):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Money & Machines studio)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError("too large")
    open(path, "wb").write(data)


def gather(tool, slug, max_pages=6):
    d = os.path.join(ROOT, "episodes", slug, "media")
    os.makedirs(d, exist_ok=True)
    out = {"tool": tool, "items": [], "checked": []}
    for url in find_pages(tool)[:max_pages * 2]:
        if len(out["checked"]) >= max_pages:
            break
        text = search.read(url)
        if len(text) < 300:
            continue
        try:
            r = ai.generate(ASK.format(tool=tool, url=url, text=text[:30000]), want_json=True, max_tokens=3000)
        except Exception as e:
            print(f"[press] {url[:60]}: {e}", flush=True)
            continue
        quote_ok = len(norm(r.get("terms_quote", ""))) >= 15 and norm(r.get("terms_quote", "")) in norm(text)
        dom = (r.get("official_domain") or "").lower().replace("www.", "")
        page_dom = urllib.parse.urlparse(url).netloc.lower().replace("www.", "")
        own_page = bool(dom) and (page_dom == dom or page_dom.endswith("." + dom))
        ok = r.get("permission") == "media_use_ok" and quote_ok and own_page
        out["checked"].append({"url": url, "owner": r.get("owner"), "permission": r.get("permission"),
                               "terms_quote": r.get("terms_quote"), "quote_found_on_page": quote_ok,
                               "makers_own_page": own_page, "used": ok})
        print(f"[press] {url[:70]}: {r.get('permission')} quote_ok={quote_ok} own={own_page}", flush=True)
        if not ok:
            continue
        for i, f in enumerate(r.get("files", [])[:12]):
            fu = urllib.parse.urljoin(url, f.get("url", ""))
            fd = urllib.parse.urlparse(fu).netloc.lower()
            if re.search(r"youtube|youtu\.be|vimeo", fu) or not (dom in fd or fd in text.lower()):
                continue  # only the maker's own files (or a CDN the page itself links to)
            ext = os.path.splitext(urllib.parse.urlparse(fu).path)[1].lower()
            if ext not in (".png", ".jpg", ".jpeg", ".webp", ".mp4", ".webm", ".mov"):
                continue
            name = f"{f.get('kind', 'file')}_{len(out['items']) + 1}{'.jpg' if ext == '.jpeg' else ext}"
            try:
                download(fu, os.path.join(d, name), 25_000_000 if ext in (".mp4", ".webm", ".mov") else 8_000_000)
            except Exception as e:
                print(f"[press] skip {fu[:60]}: {e}", flush=True)
                continue
            out["items"].append({"file": name, "kind": f.get("kind"), "what": f.get("what"), "source": fu,
                                 "page": url, "terms_quote": r["terms_quote"], "allowed": True,
                                 "credit": f"Source: {r.get('owner') or tool} press kit"})
        if out["items"]:
            break
    json.dump(out, open(os.path.join(d, "media.json"), "w"), indent=1, ensure_ascii=False)
    print(f"[press] {len(out['items'])} usable files for {tool}", flush=True)
    return out


if __name__ == "__main__":
    gather(sys.argv[1], sys.argv[2])
