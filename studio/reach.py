"""Thumbnail impressions and click rate per video per day, from YouTube's Reporting API ("reach" reports).

20 Dec 2026: YouTube's quick Analytics queries refuse these numbers ("query not supported"); they only come in the
daily bulk reports. So a reporting job is registered once (it then makes one file a day) and every day the new files
are read into data/reach.json: {video_id: {date: [impressions, click rate %]}}. Used by studio/abtest.py (title and
thumbnail tests) and studio/analytics.py (thumbnail scores and lessons).

python studio/reach.py   (daily, from abtest.yml)
"""
import csv
import io
import json
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

API = "https://youtubereporting.googleapis.com/v1"
FILE = os.path.join(ROOT, "data", "reach.json")


def _get(tok, url, raw=False):
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {tok}"})
    data = urllib.request.urlopen(req, timeout=120).read()
    return data if raw else json.loads(data)


def load():
    try:
        return json.load(open(FILE))
    except (OSError, ValueError):
        return {"job": None, "seen": [], "videos": {}}


def ensure_job(tok, r):
    if r.get("job"):
        return r["job"]
    types = _get(tok, f"{API}/reportTypes").get("reportTypes", [])
    pick = next((t["id"] for t in types if "reach" in t["id"] and t["id"].startswith("channel_")
                 and "combined" not in t["id"]), None) or next((t["id"] for t in types if "reach" in t["id"]), None)
    if not pick:
        raise RuntimeError(f"no reach report type is offered (types: {[t['id'] for t in types][:12]})")
    jobs = _get(tok, f"{API}/jobs").get("jobs", [])
    job = next((j["id"] for j in jobs if j.get("reportTypeId") == pick), None)
    if not job:
        req = urllib.request.Request(f"{API}/jobs", data=json.dumps({"reportTypeId": pick, "name": "mm-reach"}).encode(),
                                     headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
        job = json.loads(urllib.request.urlopen(req, timeout=60).read())["id"]
    r.update(job=job, report_type=pick)
    return job


def update(tok=None):
    """Reads any new daily files. Returns how many were read."""
    if tok is None:
        from studio.analytics import token
        tok = token()
    r = load()
    job = ensure_job(tok, r)
    reports = _get(tok, f"{API}/jobs/{job}/reports").get("reports", [])
    n = 0
    # (oldest first; a "backfill" file for a day YouTube corrected comes later and REPLACES that day's numbers - it
    # must never be added on top, or that day would count twice)
    for rep in sorted(reports, key=lambda x: (x.get("startTime", ""), x.get("createTime", ""))):
        if rep["id"] in r["seen"]:
            continue
        text = _get(tok, rep["downloadUrl"], raw=True).decode("utf-8", "replace")
        got = {}
        for row in csv.DictReader(io.StringIO(text)):
            vid, d = row.get("video_id"), row.get("date")
            if not vid or not d:
                continue
            try:
                imp = float(row.get("video_thumbnail_impressions") or 0)
                ctr = float(row.get("video_thumbnail_impressions_ctr") or 0)
            except ValueError:
                continue
            day = f"{d[:4]}-{d[4:6]}-{d[6:8]}" if len(d) == 8 and d.isdigit() else d[:10]
            cur = got.setdefault((vid, day), [0, 0])
            tot = cur[0] + imp  # (several rows a day - e.g. per traffic source - are combined, weighted)
            got[(vid, day)] = [tot, (cur[0] * cur[1] + imp * ctr) / tot if tot else 0]
        for (vid, day), v in got.items():
            r["videos"].setdefault(vid, {})[day] = v
        r["seen"] = (r["seen"] + [rep["id"]])[-400:]
        n += 1
    json.dump(r, open(FILE, "w"), indent=1)
    return n


def window(vid, start, end):
    """(impressions, click rate %) between two dates (inclusive), from the daily files."""
    allv = load()["videos"]
    days = allv.get(vid, {})
    rows = [v for d, v in days.items() if str(start) <= d <= str(end)]
    imp = sum(v[0] for v in rows)
    ctr = sum(v[0] * v[1] for v in rows) / imp if imp else 0
    # The files' unit (a fraction like 0.05, or a percent like 5.0) is decided once from ALL the numbers we have: a
    # fraction is never above 1. Deciding it per window made a quiet week's 0.8% look like 80% next to a 1.5% week.
    fraction = all(x[1] <= 1 for d in allv.values() for x in d.values())
    return imp, (ctr * 100 if fraction else ctr)


if __name__ == "__main__":
    print("new daily files read:", update(), flush=True)
