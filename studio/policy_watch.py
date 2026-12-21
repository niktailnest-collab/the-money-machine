"""Weekly: read YouTube's monetization and AI rules, notice any change, and tell the owner in plain words.

Keeps a copy of each page's text in data/policies/. When a page changes, the free AI summarises what changed and
what it could mean for this channel, and the summary goes to Telegram (and into data/policies/CHANGES.md).
"""
import datetime
import hashlib
import html
import os
import re
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio.notify import ask_ai, telegram  # noqa: E402

PAGES = {
    "ypp_monetization_policies": "https://support.google.com/youtube/answer/1311392?hl=en",
    "altered_synthetic_content": "https://support.google.com/youtube/answer/14328491?hl=en",
    "ypp_overview": "https://support.google.com/youtube/answer/72851?hl=en",
    "advertiser_friendly": "https://support.google.com/youtube/answer/6162278?hl=en",
    "spam_deceptive_practices": "https://support.google.com/youtube/answer/2801973?hl=en",
}
DIR = os.path.join(ROOT, "data", "policies")


def page_text(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (money-machines policy watch)"})
    raw = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "ignore")
    m = re.search(r'<div[^>]+class="[^"]*article-content[^"]*"[^>]*>(.*?)<div[^>]+class="[^"]*article-footer',
                  raw, re.S)
    body = m.group(1) if m else raw
    body = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", body, flags=re.S)
    text = html.unescape(re.sub(r"<[^>]+>", "\n", body))
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.split("\n")]
    lines = [ln for ln in lines if len(ln) > 2]
    # keep only the article: from its heading (the page title without " - YouTube Help") to "Was this helpful?"
    title = lines[0].replace(" - YouTube Help", "") if lines else ""
    start = next((i for i in range(1, len(lines)) if lines[i] == title), 0)
    end = next((i for i in range(start, len(lines)) if lines[i].startswith("Was this helpful")), len(lines))
    return "\n".join(lines[start:end])


def main():
    os.makedirs(DIR, exist_ok=True)
    changed, today = [], datetime.date.today().isoformat()
    for name, url in PAGES.items():
        try:
            new = page_text(url)
        except Exception as e:
            print(f"[policy] {name}: could not read ({type(e).__name__})", flush=True)
            continue
        path = os.path.join(DIR, f"{name}.txt")
        old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
        if old is None:
            print(f"[policy] {name}: first copy saved", flush=True)
        elif hashlib.sha256(old.encode()).hexdigest() != hashlib.sha256(new.encode()).hexdigest():
            added = [ln for ln in new.split("\n") if ln not in set(old.split("\n"))]
            removed = [ln for ln in old.split("\n") if ln not in set(new.split("\n"))]
            if len([x for x in added + removed if len(x.strip()) > 25]) > 2:  # (a date or a menu line changing
                # every week isn't a rule change: the owner isn't told about it)
                changed.append((name, url, added[:60], removed[:60]))
        open(path, "w", encoding="utf-8").write(new)
    if not changed:
        print("[policy] no changes", flush=True)
        return
    for name, url, added, removed in changed:
        summary = ask_ai(
            "You help run a faceless YouTube channel that makes dramatised anime-style stories about real people who "
            "built businesses with AI (AI images, AI voices, disclosed as altered content), plus honest AI-tool Shorts. "
            "A YouTube policy page changed. In at most 8 short plain-English lines: what changed, whether it affects "
            "this channel, and what the channel should do. If nothing important changed, say so in one line.\n\n"
            f"Page: {url}\nADDED LINES:\n" + "\n".join(added) + "\nREMOVED LINES:\n" + "\n".join(removed))
        msg = f"YouTube policy page changed: {name}\n{url}\n\n" + (summary or (
            f"{len(added)} lines added, {len(removed)} removed. (AI summary unavailable.) First new lines:\n"
            + "\n".join(added[:8])))
        telegram(msg)
        with open(os.path.join(DIR, "CHANGES.md"), "a", encoding="utf-8") as f:
            f.write(f"\n## {today} - {name}\n{url}\n\n{summary or 'no summary'}\n")


if __name__ == "__main__":
    main()
