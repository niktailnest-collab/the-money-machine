"""The studio's own exam: can the free AIs still do the checking work? Mistakes a person once found, and the studio must find again.

python studio/exam.py source|eyes|judge|all          -> data/skills_exam.json
Free models change without notice; when one gets worse, nothing breaks - the films just quietly get worse. So this runs by itself
every month (.github/workflows/skills_exam.yml) and says so when a mark falls under the line.
"""
import datetime
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
EX = os.path.join(ROOT, "tests", "exams")
OUT = os.path.join(ROOT, "data", "skills_exam.json")
LINE = dict(source=(.75, .15), eyes=(.6, .25), judge=(1, 1))  # at least this share found, at most this share of false alarms


def source():
    from studio import audit
    e = json.load(open(os.path.join(EX, "source_base44.json"), encoding="utf-8"))
    v = audit.check(e["lines"], {f["id"]: f for f in e["facts"]}, film=e.get("film", ""))
    said = {x["id"]: x["say"] for x in e["lines"]}
    bad = {k for k, a in v.items() if not a["ok"]}
    wrong = set(e["wrong"])
    show = lambda k: dict(id=k, line=said[k], extra=v[k]["extra"], fix=v[k]["fix"], first=v[k].get("first"))  # noqa: E731
    return dict(found=len(bad & wrong), of=len(wrong), false=len(bad - wrong), clean=len(said) - len(wrong), by=sorted({a["by"] for a in v.values() if a.get("by")}),
                missed=[show(k) for k in sorted(wrong - bad)], caught=[show(k) for k in sorted(bad & wrong)], alarms=[show(k) for k in sorted(bad - wrong)])


def eyes():
    from studio import watch
    e = json.load(open(os.path.join(EX, "eyes_base44.json"), encoding="utf-8"))
    pics = {s["shot"]: [open(os.path.join(EX, "eyes", f"{s['shot']:03d}{k}.jpg"), "rb").read() for k in "ab"] for s in e["shots"]}
    r = watch.inspect(e["shots"], pics)
    got = {}
    for f in r["real"]:
        if f["kind"] != "label":
            got.setdefault(f["shot"], []).append(f)
    truth = {int(k): v for k, v in e["truth"].items()}
    ai_shots = {s["shot"] for s in e["shots"] if s["ai"]}
    clean = [s["shot"] for s in e["shots"] if s["shot"] not in truth and s["shot"] not in e.get("either", [])]
    show = lambda n: [f"{f['kind']}: {f['what']}" for f in got.get(n, [])]  # noqa: E731
    return dict(found=sum(n in got for n in truth), of=len(truth), false=sum(n in got for n in clean), clean=len(clean), by=r["by"], looked_at=len(r["seen"]), shots=len(e["shots"]),
                labels_found=len({f["shot"] for f in r["real"] if f["kind"] == "label"}), labels=len(ai_shots), first_look=sorted({(f["shot"], f["kind"]) for f in r["first"] if f["kind"] != "label"}),
                missed={n: truth[n] for n in truth if n not in got}, caught={n: show(n) for n in truth if n in got}, alarms={n: show(n) for n in clean if n in got}, notes=r["notes"], seen=r["seen"])


def google():
    """Which models does our Google key reach, and which of the able ones can judge? (Each has a daily allowance of its own.)"""
    import re
    import urllib.request
    from studio import ai, doc_write as W
    r = json.loads(urllib.request.urlopen(urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=1000", headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]}), timeout=60).read())
    names = [m["name"].split("/")[-1] for m in r.get("models", []) if "generateContent" in (m.get("supportedGenerationMethods") or [])]
    print("GOOGLE:", names, flush=True)
    e = json.load(open(os.path.join(EX, "judge.json"), encoding="utf-8"))
    for m in [n for n in names if re.fullmatch(r"gemini-(4-\w+|helium|hydrogen|\d+-helium|2\.5-pro)(-preview)?|gemma-4-31b-it", n)]:
        ai.models = lambda k, m=m: [m] if k == "gemini" else []
        ai._spent.clear(), ai._rest.clear()
        for k in ("good", "weak"):
            t = time.time()
            try:
                v = W.judge(e[k]["doc"], e[k]["facts"])
                print(f"GOOGLE {m}: {k} {W.average(v):.1f} in {time.time() - t:.0f} s {v['scores']} wrong {v['wrong'][:3]}", flush=True)
            except Exception as x:  # noqa: BLE001
                print(f"GOOGLE {m}: {k} -- {type(x).__name__} {str(x)[:260]}", flush=True)
                break


def looks():
    """How many of the known mistakes does each high-volume AI notice at the first look (before the strong one decides)?"""
    from studio import ai, audit
    e = json.load(open(os.path.join(EX, "source_base44.json"), encoding="utf-8"))
    audit.confirm = lambda items, facts: {(x["id"], x["n"]): dict(right=True, fix="") for x in items}
    for k, url, key in (("openrouter", "https://openrouter.ai/api/v1/models", "OPENROUTER_API_KEY"), ("nvidia", "https://integrate.api.nvidia.com/v1/models", "NVIDIA_API_KEY")):
        try:
            print("HAS", k, [x["id"] for x in ai._get(url, {"Authorization": f"Bearer {os.environ[key]}"})["data"] if x["id"].endswith(":free") or k == "nvidia"], flush=True)
        except Exception as x:  # noqa: BLE001
            print("HAS", k, type(x).__name__, flush=True)
    for kind, m in [("gemini", m) for m in ai.models("gemini") if "lite" in m] + [("cloudflare", m) for m in ai.models("cloudflare")[1:2]] + [("groq", m) for m in ai.models("groq") if "120b" in m]:
        ai.models = lambda k, kind=kind, m=m: [m] if k == kind else []
        ai.JUDGES, was = ai.re.compile("."), ai.JUDGES
        ai._spent.clear(), ai._rest.clear()
        try:
            v = audit.check(e["lines"], {f["id"]: f for f in e["facts"]}, film=e.get("film", ""))
            bad = {k for k, a in v.items() if not a["ok"]}
            print(f"LOOK {kind}:{m} noticed {len(bad & set(e['wrong']))} of {len(e['wrong'])}, marked {len(bad - set(e['wrong']))} good lines of {len(v) - len(e['wrong'])} ({ai.last_model})", flush=True)
        except Exception as x:  # noqa: BLE001
            print(f"LOOK {kind}:{m} -- {type(x).__name__} {str(x)[:250]}", flush=True)
        ai.JUDGES = was


def allowance():
    """What exactly does Google say when it refuses? One tiny question to each of our models, its whole answer printed."""
    import urllib.error
    from studio import ai
    for m in ai.models("gemini"):
        try:
            print("ALLOWANCE", m, "answers:", ai._gemini(m, "Say ok.", False, False, None, 200)[:20], flush=True)
        except urllib.error.HTTPError as e:
            print("ALLOWANCE", m, e.code, " ".join(e.read().decode("utf-8", "replace").split())[:1500], flush=True)
        except Exception as e:  # noqa: BLE001
            print("ALLOWANCE", m, type(e).__name__, flush=True)


def pens(slug):
    """Which free Google models can write? Each plans and writes a whole draft about a story researched long ago; a person reads them side by side."""
    from studio import ai, doc as D, doc_write as W
    R = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "episodes", slug, "research.json"), encoding="utf-8"))
    W.STORY, fx, F, les, hosts = True, D.facts_of(R), W.facts(R), W.learned(), W.site_hosts(R)
    for m in ("gemini-4-hydrogen", "gemini-4-helium", "gemini-helium", "gemini-3.8-flash", "gemini-3.7-flash"):
        ai.models = lambda k, m=m: [m] if k == "gemini" else []
        ai._spent.clear(), ai._rest.clear()
        t = time.time()
        try:
            O = W.outline(R, F, "", les, hosts, slug)
            O["slug"], home = slug, str(O.get("home") or hosts[0])
            r = W.whole(R, F, O, W.page_list(R, home), les, "")
            print(f"\nPEN {m}: {time.time() - t:.0f} s\nTITLE: {O['title']}\nQUESTION: {O['question']}", flush=True)
            for i, c in enumerate(r["chapters"]):
                print(f"-- {O['chapters'][i]['title']}: " + " ".join(ln["say"] for ln in W.tidy(c["lines"], W.LETTERS[i], W.page_list(R, home), fx, keep_bad=True)[0]), flush=True)
        except Exception as x:  # noqa: BLE001
            print(f"PEN {m}: -- after {time.time() - t:.0f} s {type(x).__name__} {str(x)[:500]}", flush=True)


def judge():
    """Does the judge still tell a good script from a weak one? Both are real; the owner published the first."""
    from studio import ai, doc_write as W
    e = json.load(open(os.path.join(EX, "judge.json"), encoding="utf-8"))
    if os.environ.get("EACH_JUDGE"):  # which of the free models is the best judge today?
        import re
        for p in ai.BEST_JUDGES:
            ai.JUDGES = re.compile(p)
            for k in ("good", "weak"):
                try:
                    v = W.judge(e[k]["doc"], e[k]["facts"])
                    print(f"JUDGE {p}: {k} {W.average(v):.1f} by {v['by']} {v['scores']} wrong {len(v['wrong'])}, newcomer {v['newcomer']['by']} lost {v['lost']}", flush=True)
                except Exception as x:  # noqa: BLE001
                    print(f"JUDGE {p}: {k} -- {type(x).__name__} {str(x)[:300]}", flush=True)
        ai.JUDGES = re.compile("|".join(ai.BEST_JUDGES))
    r = {k: W.judge(e[k]["doc"], e[k]["facts"]) for k in ("good", "weak")}
    a, b = (round(W.average(r[k]), 1) for k in ("good", "weak"))
    return dict(found=int(a >= 6.8) + int(b < 6.4) + int(a - b >= 1), of=3, false=0, clean=1, by=sorted({x["by"] or "?" for x in r.values()}), good=a, weak=b,
                marks={k: v["scores"] for k, v in r.items()}, said={k: dict(wrong=v["wrong"], weak=v["weak"][:3], newcomer=v["newcomer"]) for k, v in r.items()})


def main(which="all"):
    if which == "google":
        return google() or []
    if which == "demand":  # what does the studio measure for stories we know the answer to?
        from studio import demand
        for n, p in (("Dario Amodei", "Anthropic"), ("Jensen Huang", "Nvidia"), ("Aravind Srinivas", "Perplexity"), ("Roy Lee", "Cluely"), ("Michael Truell", "Cursor"), ("Anton Osika", "Lovable"),
                     ("Claire Vo", "ChatPRD"), ("Maor Shlomo", "Base44"), ("Zain Javaid", "Ghost"), ("Batuhan Özyön", "Scrape.do")):
            d = demand.measure(n, p) or {}
            print(f"DEMAND {p}: {d.get('wanted')} third {d.get('third')} small {d.get('small')} {[(v['title'][:60], v['views']) for v in d.get('videos', [])[:3]]}", flush=True)
        print("DEMAND typed:", demand.asked("anthropic"), flush=True)
        for v in demand.rising():
            print(f"RISING {v['views']} views, {v['subscribers']} subs: {v['title']} ({v['channel']})", flush=True)
        return []
    if which == "looks":
        return looks() or []
    if which == "allowance":
        return allowance() or []
    if which.startswith("pens"):
        return pens(which.split()[1]) or []
    old = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {}
    low = []
    for k, f in (("source", source), ("judge", judge), ("eyes", eyes)):
        if which not in (k, "all"):
            continue
        try:
            r = f()
        except Exception as e:  # noqa: BLE001 (no free AI right now is not a bad mark)
            old.setdefault(k, {})["last_try"] = f"{datetime.date.today()}: {type(e).__name__}: {str(e)[:200]}"
            print(k, "could not be held:", old[k]["last_try"], flush=True)
            continue
        if k == "eyes" and r["looked_at"] < .8 * r["shots"]:
            old.setdefault(k, {})["partly"] = r
            old[k]["last_try"] = f"{datetime.date.today()}: only {r['looked_at']} of {r['shots']} pictures could be looked at: {r['notes'][:1]}"
            print(k, "could not be held:", old[k]["last_try"], flush=True)
            continue
        ok = r["found"] / r["of"] >= LINE[k][0] and r["false"] / max(1, r["clean"]) <= LINE[k][1]
        old[k] = dict(r, passed=ok, on=str(datetime.date.today()))
        print(f"{k}: found {r['found']} of {r['of']} known mistakes, {r['false']} false alarm(s) on {r['clean']} good ones -> {'PASS' if ok else 'FAIL'} ({', '.join(r['by'])})", flush=True)
        if not ok:
            low.append(k)
    json.dump(old, open(OUT, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    return low


if __name__ == "__main__":
    bad = main(*sys.argv[1:2])
    if bad and "--tell" in sys.argv:
        from studio import notify
        notify.telegram("⚠️ The studio's monthly self-test: " + " and ".join({"source": "checking scripts against their sources", "eyes": "spotting picture mistakes", "judge": "telling a good script from a weak one"}[b] for b in bad)
                        + " got worse (a free AI model probably changed). Watch the next films a little more closely before you approve them.")
