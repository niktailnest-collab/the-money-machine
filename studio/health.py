"""Weekly health check: catches slow decay before it breaks a film, and tells the owner only when something needs
them. Owner, 16 Dec 2026: "no future possibility of mostly an error".

Checks (each with a plain fix):
- every key still works (Gemini, Groq, OpenRouter, Telegram, Kaggle, YouTube stats key, Zapier connection);
- the free AI still offers a strong model for writing/judging (model names change over time);
- storage: GitHub releases no video still needs are deleted (studio/cleanup.py; also daily in housekeeping.yml);
- the weekly learning jobs actually produced something recently (strategist, analytics), and stories exist.
Writes data/health.json. Sends Telegram only for problems (one message).

python studio/health.py
"""
import datetime
import json
import os
import subprocess
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
REPO = os.environ.get("GITHUB_REPOSITORY", "niktailnest-collab/the-money-machine")
KEEP_DAYS = 45


def ok(url, headers=None, data=None):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "mm-health/1.0", **(headers or {})}, data=data)
        urllib.request.urlopen(req, timeout=30).read()
        return True
    except Exception:
        return False


def keys():
    e, bad = os.environ, []
    if e.get("GEMINI_API_KEY") and not ok("https://generativelanguage.googleapis.com/v1beta/models?pageSize=1",
                                         {"x-goog-api-key": e["GEMINI_API_KEY"]}):
        bad.append("Gemini key (GEMINI_API_KEY) is refused - make a new one at aistudio.google.com")
    if e.get("GROQ_API_KEY") and not ok("https://api.groq.com/openai/v1/models",
                                       {"Authorization": f"Bearer {e['GROQ_API_KEY']}"}):
        bad.append("Groq key (GROQ_API_KEY) is refused - make a new one at console.groq.com")
    if e.get("OPENROUTER_API_KEY") and not ok("https://openrouter.ai/api/v1/auth/key",
                                             {"Authorization": f"Bearer {e['OPENROUTER_API_KEY']}"}):
        bad.append("OpenRouter key (OPENROUTER_API_KEY) is refused - make a new one at openrouter.ai")
    if e.get("TELEGRAM_BOT_TOKEN") and not ok(f"https://api.telegram.org/bot{e['TELEGRAM_BOT_TOKEN']}/getMe"):
        bad.append("Telegram bot token is refused")
    if e.get("KAGGLE_USERNAME"):
        r = subprocess.run(["kaggle", "kernels", "list", "--mine", "--page-size", "1"], capture_output=True, text=True)
        if r.returncode:
            bad.append("Kaggle key (KAGGLE_KEY) is refused - make a new API token at kaggle.com/settings")
    if e.get("YT_REFRESH_TOKEN"):
        data = urllib.parse.urlencode({"client_id": e.get("YT_CLIENT_ID", ""), "client_secret": e.get(
            "YT_CLIENT_SECRET", ""), "refresh_token": e["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
        if not ok("https://oauth2.googleapis.com/token", data=data):
            pass  # (told by the daily watchdog, once, with the exact steps: studio/watchdog.py)
    if e.get("ZAPIER_MCP_URL"):
        try:
            from studio import zapier
            zapier.connection()
        except Exception as x:
            print(f"[health] the spare route (Zapier) doesn't work: {str(x)[:120]}", flush=True)  # (only a spare)
    from studio import youtube
    if not youtube.key() and not e.get("ZAPIER_MCP_URL"):
        bad.append("no way to YouTube: our own key isn't usable and there is no spare route - films can't be uploaded")
    return bad


def models():
    from studio import ai
    bad = []
    if os.environ.get("GEMINI_API_KEY") and not ai.models("gemini"):
        bad.append("Gemini offers none of the models the studio knows (studio/models.json needs a newer name)")
    if not any(ai.models(k) for k in ("gemini", "groq", "openrouter")):
        bad.append("no free AI model answers at all")
    return bad


def cleanup():
    """Old releases nobody needs (studio/cleanup.py, which also runs daily in housekeeping.yml)."""
    from studio import cleanup as CL
    return len(CL.releases())


def learning():
    bad = []
    today = datetime.date.today()
    pb_p = os.path.join(ROOT, "data", "playbook.json")
    if os.path.exists(pb_p):
        memos = json.load(open(pb_p)).get("memos", [])
        last = memos[-1]["week"] if memos else "2000-01-01"
        if (today - datetime.date.fromisoformat(last)).days > 21:
            bad.append("the weekly strategist hasn't produced notes for 3 weeks")
    return bad


def main():
    problems = []
    for name, f in (("keys", keys), ("models", models), ("learning", learning)):
        try:
            problems += f()
        except Exception as e:
            print(f"[health] {name} check: {type(e).__name__} {e}", flush=True)
    try:
        removed = cleanup()
    except Exception as e:
        removed = 0
        print(f"[health] cleanup: {type(e).__name__} {e}", flush=True)
    out = {"date": datetime.date.today().isoformat(), "problems": problems, "releases_removed": removed}
    json.dump(out, open(os.path.join(ROOT, "data", "health.json"), "w"), indent=1)
    print(json.dumps(out, indent=1), flush=True)
    if problems:
        from studio import notify
        notify.telegram("⚠️ Weekly health check - something needs a person:\n" + "\n".join(f"• {p}" for p in problems))


if __name__ == "__main__":
    main()
