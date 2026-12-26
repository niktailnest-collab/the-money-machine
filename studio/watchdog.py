"""The watchdog, daily (housekeeping.yml): is every loop still producing something? One plain Telegram message
only when something is stale or broken - and the same problem is not repeated every day.

Why (20 Dec 2026): each loop reports only about itself. If a weekly job silently stops (a workflow disabled by
GitHub after 60 days without a push, a changed API, an expired key), nobody notices for months.

Checks (each with what the owner can do, usually nothing):
- trends weekly, strategist weekly, analytics weekly, policy check weekly, A/B tests + reach daily, builder daily,
  housekeeping daily, the conductor (every few minutes): their workflow's last successful run;
- the film in progress is moving (no step older than its limit, no Kaggle job stuck), and films keep coming;
- an approved film is really uploaded (no upload waiting for days), and the last upload isn't long ago;
- the YouTube stats key still works (Google cancels it after 7 days while the Google app is in "Testing", or when
  the password changes): one message with the exact steps;
- the $0 rule: the repository is still public (private repositories pay for Actions minutes after a free
  allowance), and the OpenRouter key has spent nothing;
- the free allowances (studio/budget.py) aren't nearly used up.
Writes data/watchdog.json. Telegram: when the set of problems changes, or once a week while they last.

python studio/watchdog.py
"""
import datetime
import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
REPO = os.environ.get("GITHUB_REPOSITORY", "niktailnest-collab/the-money-machine")
FILE = os.path.join(ROOT, "data", "watchdog.json")
REMIND_DAYS = 7

# workflow file -> (most hours since its last success before it counts as stale, plain name, what the owner does)
LOOPS = {
    "trends.yml": (8 * 24 + 12, "the weekly trend check", "nothing - it tries again next Monday"),
    "strategist.yml": (8 * 24 + 12, "the weekly strategist", "nothing - it tries again next Saturday"),
    "analytics.yml": (8 * 24 + 12, "the weekly results report", "nothing - it tries again next Sunday"),
    "policy_watch.yml": (8 * 24 + 12, "the weekly YouTube rules check", "nothing"),
    "abtest.yml": (50, "the daily thumbnail/title tests and reach numbers", "nothing"),
    "builder.yml": (50, "the daily builder", "nothing"),
    "housekeeping.yml": (50, "the daily clean-up", "nothing"),
    # (GitHub starts it only every 4 to 8 hours, not every 10 minutes: 3 hours gave false alarms, 22 Dec 2026)
    "conductor.yml": (14, "the conductor (the studio's manager)",
                           "if this stays, open GitHub > Actions and press 'Enable workflow' on any workflow that "
                           "shows as disabled"),
}
STEP_LIMIT_H = {"research": 8, "write": 8, "draft": 15, "judge": 8, "cast": 15, "paint": 15, "pick": 4, "cut": 8,
                "thumb_plan": 8, "thumb_paint": 15, "thumb_make": 4, "inspect": 5, "upload": 6, "doc_write": 8, "doc_prepare": 6, "doc_paint": 15, "doc_cut": 9, "doc_watch": 8, "doc_draft": 16, "short_wait": 6, "short_upload": 6, "remake": 15}
YT_STEPS = ("1) On a computer, open console.cloud.google.com > Google Auth Platform > Audience and check the app "
            "is 'In production' (in 'Testing' Google cancels the key every 7 days). "
            "2) Open developers.google.com/oauthplayground, gear icon > 'Use your own OAuth credentials' (the "
            "YT_CLIENT_ID and YT_CLIENT_SECRET). 3) Scopes: https://www.googleapis.com/auth/youtube "
            "https://www.googleapis.com/auth/yt-analytics.readonly > Authorize > choose the Money & Machines "
            "channel > Exchange for tokens. 4) Copy the Refresh token into GitHub > Settings > Secrets > Actions > "
            "YT_REFRESH_TOKEN. Full guide: docs/YOUTUBE_SETUP.md. Films keep being made meanwhile; uploads use the "
            "spare route (Zapier, 100 free tasks a month); "
            "the learning from YouTube's numbers pauses.")


def _now():
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


def _hours(iso, now):
    try:
        t = datetime.datetime.fromisoformat(str(iso).replace("Z", "")[:19])
    except ValueError:
        return None
    return (now - t).total_seconds() / 3600


def last_success(workflow):
    """ISO time of the workflow's newest successful run, '' if none, None if GitHub couldn't be asked."""
    r = subprocess.run(["gh", "api", f"repos/{REPO}/actions/workflows/{workflow}/runs?status=success&per_page=1",
                        "--jq", ".workflow_runs[0].created_at // \"\""], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def workflow_state(workflow):
    r = subprocess.run(["gh", "api", f"repos/{REPO}/actions/workflows/{workflow}", "--jq", ".state"],
                       capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def check_loops(now, success=last_success, state=workflow_state):
    out = []
    for wf, (limit, name, todo) in LOOPS.items():
        if not os.path.exists(os.path.join(ROOT, ".github", "workflows", wf)):
            continue
        st = state(wf)
        if st and st.startswith("disabled"):
            out.append((f"disabled:{wf}", f"{name} is switched off on GitHub ({st})",
                        "open GitHub > Actions, pick it on the left and press 'Enable workflow'"))
            continue
        t = success(wf)
        if t is None:
            continue  # GitHub couldn't be asked: no guessing
        h = _hours(t, now) if t else None
        if h is None or h > limit:
            ago = f"{h / 24:.0f} days ago" if h is not None else "never"
            out.append((f"stale:{wf}", f"{name} hasn't finished successfully for a while (last: {ago})", todo))
    return out


def check_films(st, ledger, now):
    out = []
    if st.get("paused"):
        return out
    for slug, v in (st.get("videos") or {}).items():
        step = v.get("step")
        if step in ("done", "stopped") or v.get("waiting"):
            continue
        h = _hours(v.get("since", ""), now)
        if step == "waiting_retry":
            if h is not None and h > 4 * 24 and v.get("retry_step") in ("upload", "short_upload"):
                out.append((f"upload:{slug}", f"{v.get('title', slug)} was approved but hasn't reached YouTube for "
                                              f"{h / 24:.0f} days",
                            "nothing unless this stays a week; then renew the YouTube key (docs/YOUTUBE_SETUP.md, "
                            "part 4)"))
            continue
        limit = STEP_LIMIT_H.get(step)
        if limit and h is not None and h > limit + 2:
            out.append((f"stuck:{slug}:{step}", f"{v.get('title', slug)} has been at '{step}' for {h:.0f} hours",
                        "nothing - stuck steps are cancelled and retried by themselves; if it stays for days, "
                        "send /retry"))
    longs = [v for v in (st.get("videos") or {}).values() if v.get("kind", "long") == "long"]
    last_start = max((str((v.get("history") or [""])[0])[:10] for v in longs), default="")
    if last_start and (_hours(last_start + "T00:00:00", now) or 0) > 21 * 24:
        out.append(("no-new-film", "no new film has been started for 3 weeks",
                    "nothing - if it lasts, suggest a person with the ✍️ button"))
    ups = [str(v.get("published") or v.get("made") or "")[:10] for v in ledger.get("videos", [])
           if v.get("youtube_id") and v.get("kind", "long") in ("long", "film")]
    if ups and (_hours(max(ups) + "T00:00:00", now) or 0) > 30 * 24 and longs:
        out.append(("no-upload", f"no film has gone up on YouTube since {max(ups)}",
                    "check Telegram for a film waiting for your OK"))
    return out


def yt_key():
    """None if fine (or not set up), else Google's reason the key is refused."""
    e = os.environ
    if not (e.get("YT_CLIENT_ID") and e.get("YT_CLIENT_SECRET") and e.get("YT_REFRESH_TOKEN")):
        return None
    data = urllib.parse.urlencode({"client_id": e["YT_CLIENT_ID"], "client_secret": e["YT_CLIENT_SECRET"],
                                   "refresh_token": e["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
    try:
        urllib.request.urlopen("https://oauth2.googleapis.com/token", data=data, timeout=30).read()
        return None
    except urllib.error.HTTPError as x:
        try:
            why = json.loads(x.read()).get("error", "")
        except Exception:
            why = ""
        return why or f"HTTP {x.code}"
    except Exception:
        return None  # (network hiccup: not the key's fault)


def check_money():
    out = []
    r = subprocess.run(["gh", "api", f"repos/{REPO}", "--jq", ".private"], capture_output=True, text=True)
    if r.returncode == 0 and r.stdout.strip() == "true":
        out.append(("private-repo", "the GitHub repository is now private: GitHub Actions is only free without "
                                    "limits for public repositories, so the studio would stop (or cost money)",
                    "GitHub > the repository > Settings > General > Danger Zone > Change visibility > Public"))
    k = os.environ.get("OPENROUTER_API_KEY")
    if k:
        try:
            req = urllib.request.Request("https://openrouter.ai/api/v1/key",
                                         headers={"Authorization": f"Bearer {k}", "User-Agent": "mm-watchdog"})
            d = json.loads(urllib.request.urlopen(req, timeout=30).read()).get("data", {})
            if float(d.get("usage") or 0) > 0 and not d.get("is_free_tier", True):
                out.append(("openrouter-paid", f"the OpenRouter key shows ${float(d['usage']):.2f} spent",
                            "openrouter.ai > Settings > Credits: remove any card / credits (the studio only "
                            "uses free models)"))
        except Exception:
            pass
    try:
        from studio import budget
        if budget.left("zapier") < budget.ZAPIER_RESERVE // 2:
            out.append(("zapier-low", f"Zapier's tasks for this month are nearly used up ({budget.summary()})",
                        "nothing - tests and playlists pause and uploads go first; uploads wait for next month "
                        "if it runs out"))
    except Exception:
        pass
    return out


def message(problems):
    lines = ["🐕 Watchdog: something has stopped or is stale."]
    for _, what, todo in problems:
        lines.append(f"• {what}.\n   What you can do: {todo}.")
    lines.append("Everything else is working. (I'll remind you in a week if this stays.)")
    return "\n".join(lines)


def run(now=None, st=None, ledger=None, success=last_success, state=workflow_state, key=yt_key,
        money=check_money, send=None, path=None):
    now = now or _now()
    path = path or FILE
    if st is None:
        st = json.load(open(os.path.join(ROOT, "data", "state.json")))
    if ledger is None:
        from studio import variety
        ledger = variety.load_ledger()
    problems = []
    for f in (lambda: check_loops(now, success, state), lambda: check_films(st, ledger, now), money):
        try:
            problems += f()
        except Exception as e:
            print(f"[watchdog] a check failed: {type(e).__name__} {e}", flush=True)
    why = key()
    if why:
        problems.append(("yt-key", f"Google refused the YouTube stats key ({why})", YT_STEPS))
    try:
        prev = json.load(open(path))
    except (OSError, ValueError):
        prev = {}
    keys = sorted(k for k, _, _ in problems)
    last = prev.get("sent", "")
    due = bool(problems) and (keys != prev.get("problems") or
                              (_hours(last, now) or 1e9) >= REMIND_DAYS * 24)
    out = {"checked": now.isoformat(timespec="seconds") + "Z", "problems": keys,
           "sent": now.isoformat(timespec="seconds") + "Z" if due else last,
           "details": [w for _, w, _ in problems]}
    if due:
        (send or _send)(message(problems))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(out, open(path, "w"), indent=1, ensure_ascii=False)
    print(json.dumps(out, indent=1, ensure_ascii=False), flush=True)
    return out


def _send(text):
    from studio import notify
    notify.telegram(text)


if __name__ == "__main__":
    run()
