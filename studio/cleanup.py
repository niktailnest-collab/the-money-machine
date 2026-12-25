"""Housekeeping, daily (housekeeping.yml): storage and files must not grow without end.

Why (20 Dec 2026): about 100 GitHub releases / 16.7 GB piled up in one week (Kaggle outputs, cut parts of every
try, every film version), and several data files only ever grow (study notes, lessons, logs, the state's finished
videos). Over months that slows every checkout, every commit and every AI prompt that reads them.

1. Releases (`releases()`): only our own prereleases, and never one still needed:
   - every tag a video still being made or waiting points to (state.json *_tag / *_tags), plus everything of that
     video from the last KEEP_ACTIVE_DAYS days and the newest 2 of each kind for it (cut parts kept for retries);
   - a published film's final film / thumbnails / Short (its film_tag, thumbs_tag, clip_tag) for KEEP_FINAL_DAYS
     after it was finished (remakes and re-uploads), and Shorts still waiting in the Shorts calendar;
   - anything younger than MIN_AGE_DAYS (a job may be about to read it), and the newest KEEP_PER_KIND of each kind.
   Everything else (old intermediates: Kaggle outputs, cut parts, older film versions, tests) is deleted, at most
   MAX_DELETE a run, and each deletion is logged in data/cleanup_log.json. If the state can't be read: nothing.
2. Files (`rotate()`): weekly study notes beyond the newest 12, lessons files beyond their newest 40 (near-duplicates
   merged), the doctor's log, the policy change log, old reach days, the playbook's old dropped rules and done
   build ideas - all trimmed. Finished videos older than ARCHIVE_DAYS move from state.json to data/archive/ as a
   small stub (name, product, step, note, tags, ids, first history line), so state.json stays small - done by the
   conductor itself once a day (`archive_state`), because it is the only writer of state.json.
Every write happens only if something really changed (no pointless commits).

python studio/cleanup.py            -> both (deletes for real)
python studio/cleanup.py --dry      -> print what would be deleted / trimmed, change nothing
"""
import datetime
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
REPO = os.environ.get("GITHUB_REPOSITORY", "niktailnest-collab/the-money-machine")

MIN_AGE_DAYS = 3
KEEP_ACTIVE_DAYS = 7
KEEP_FINAL_DAYS = 60
KEEP_PER_KIND = 3
MAX_DELETE = 80
ARCHIVE_DAYS = 30
LOG = os.path.join(ROOT, "data", "cleanup_log.json")
KINDS = r"kaggle-(write|cast|film|thumb|sets|inspect|study|doc)|docassets|film|thumbs|cutparts|clip"  # what the studio makes now


def _settings():
    try:
        return json.load(open(os.path.join(ROOT, "data", "settings.json")))
    except (OSError, ValueError):
        return {}


def kind_of(tag, slugs):
    """('kaggle-film', 'typingmind') for 'kaggle-film-typingmind-51'; slug None if it belongs to no known video."""
    t = re.sub(r"-r?\d+$", "", tag)
    t = re.sub(r"-[0-9a-f]{8,}$", "", t)  # cutparts-<slug>-<hash>
    for s in sorted(slugs, key=len, reverse=True):
        if t.endswith("-" + s) or f"-{s}-" in t + "-":
            k = t[:t.rfind(s)].rstrip("-") if t.endswith(s) else t.split(f"-{s}")[0]
            return k or "other", s
    return re.sub(r"-[a-z0-9]+$", "", t) if "-" in t else t, None


def plan_releases(releases, st, queue_tags=(), today=None):
    """Which releases to delete. releases: [{"tag", "created" (ISO), "prerelease": bool}]. Returns (delete, keep)
    as lists of (tag, why)."""
    now = datetime.datetime.combine(today or datetime.date.today(), datetime.time(12))
    vids = st.get("videos") or {}
    slugs = set(vids)
    needed = set(queue_tags)

    def tags_of(v):
        out = set()
        for k, x in v.items():
            if k.endswith("tag") and isinstance(x, str) and x:
                out |= set(x.split())
            if k.endswith("tags") and isinstance(x, list):
                out |= {str(t) for t in x}
        return out

    active = {s for s, v in vids.items() if v.get("step") not in ("done", "stopped")}
    final = {}
    for s, v in vids.items():
        if s in active:
            needed |= tags_of(v)
        elif v.get("step") == "done":
            for k in ("film_tag", "thumbs_tag", "clip_tag", "prev_thumbs_tag"):
                if v.get(k):
                    final[v[k]] = str(v.get("since") or "")[:10]
    rels = sorted((r for r in releases if r.get("tag")), key=lambda r: r.get("created", ""), reverse=True)
    per_kind, per_kind_slug, delete, keep = {}, {}, [], []
    for r in rels:
        tag = r["tag"]
        kind, slug = kind_of(tag, slugs)
        try:
            age = (now - datetime.datetime.fromisoformat(r["created"].replace("Z", ""))).days
        except (KeyError, ValueError):
            age = 0
        per_kind[kind] = per_kind.get(kind, 0) + 1
        ks = (kind, slug)
        per_kind_slug[ks] = per_kind_slug.get(ks, 0) + 1
        why = None
        if not r.get("prerelease", True):
            why = "a full release (made by a person)"
        elif tag in needed:
            why = "a video still being made or waiting needs it"
        elif tag in final:
            try:
                done_age = (now.date() - datetime.date.fromisoformat(final[tag])).days
            except ValueError:
                done_age = 0
            if done_age < KEEP_FINAL_DAYS:
                why = f"final assets of a finished film (kept {KEEP_FINAL_DAYS} days for remakes)"
        if not why and age < MIN_AGE_DAYS:
            why = "made in the last few days"
        if not why and slug in active and (age < KEEP_ACTIVE_DAYS or per_kind_slug[ks] <= 2):
            why = "recent output of a video being made"
        if not why and per_kind[kind] <= KEEP_PER_KIND and re.fullmatch(KINDS,
                                                                       kind):
            why = "one of the newest of its kind"
        (keep if why else delete).append((tag, why or f"old {kind} ({age} days)"))
    return delete, keep


def list_releases():
    r = subprocess.run(["gh", "api", "--paginate", f"repos/{REPO}/releases?per_page=100", "--jq",
                        '.[] | [.tag_name, .created_at, .prerelease] | @tsv'], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"can't list releases: {r.stderr[-200:]}")
    out = []
    for ln in r.stdout.splitlines():
        try:
            tag, made, pre = ln.split("\t")
        except ValueError:
            continue
        out.append({"tag": tag, "created": made, "prerelease": pre == "true"})
    return out


def releases(dry=False, runner=None, listing=None, today=None):
    """Deletes old releases nobody needs. Returns the tags deleted (or that would be, with dry=True)."""
    try:
        st = json.load(open(os.path.join(ROOT, "data", "state.json")))
        from studio import shorts_queue
        q = {i.get("tag") for i in shorts_queue.load()["items"] if i.get("status") in ("queued", "uploading")}
    except Exception as e:
        print(f"[cleanup] can't tell what is still needed ({type(e).__name__}): nothing deleted", flush=True)
        return []
    delete, _ = plan_releases(listing if listing is not None else list_releases(), st, q, today)
    delete = delete[:MAX_DELETE]
    gone = []
    run = runner or (lambda tag: subprocess.run(["gh", "release", "delete", tag, "--repo", REPO, "--yes",
                                                 "--cleanup-tag"], capture_output=True, text=True).returncode == 0)
    for tag, why in delete:
        print(f"[cleanup] {'would delete' if dry else 'deleting'} {tag}: {why}", flush=True)
        if dry or run(tag):
            gone.append(tag)
    if gone and not dry:
        log = _load(LOG, {"deleted": []})
        day = (today or datetime.date.today()).isoformat()
        log["deleted"] = (log.get("deleted", []) + [{"day": day, "tag": t, "why": w} for t, w in delete
                                                     if t in gone])[-300:]
        _save(LOG, log)
    return gone


# ------------------------------------------------------------------ files
def _load(p, default):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _save(p, data):
    """Writes only if the text changed. Returns True if it did."""
    text = json.dumps(data, indent=1, ensure_ascii=False) + "\n"
    try:
        old = open(p, encoding="utf-8").read()
        if old == text or (old.strip() and json.loads(old) == data):
            return False
    except (OSError, ValueError):
        pass
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(text)
    return True


def trim_lessons(items, keep=40):
    """Lessons stay short but keep the most useful: near-duplicates merged (the newest wording kept, and a lesson
    learned again counts as confirmed and is kept first), then the newest `keep`."""
    import difflib
    out, hits = [], []
    for x in items:
        s = str(x)
        same = next((i for i, o in enumerate(out)
                     if difflib.SequenceMatcher(None, s.lower(), str(o).lower()).ratio() >= 0.85), None)
        if same is None:
            out.append(x)
            hits.append(1)
        else:  # learned again: newest wording, moved to the end (fresh)
            n = hits.pop(same) + 1
            out.pop(same)
            out.append(x)
            hits.append(n)
    if len(out) <= keep:
        return out
    confirmed = [i for i, h in enumerate(hits) if h > 1][-keep // 2:]
    rest = [i for i in range(len(out)) if i not in confirmed]
    chosen = set(confirmed) | set(rest[-(keep - len(confirmed)):])
    return [x for i, x in enumerate(out) if i in chosen]


def archive_state(st, today=None, days=ARCHIVE_DAYS, archive_path=None):
    """Finished videos (done/stopped) older than `days` leave state.json for data/archive/videos-<year>.json; a
    small stub stays (everything that still reads them: the people registry, monthly counts, release cleanup).
    Returns the number archived."""
    today = today or datetime.date.today()
    n = 0
    for slug, v in list((st.get("videos") or {}).items()):
        if v.get("step") not in ("done", "stopped") or v.get("archived"):
            continue
        try:
            age = (today - datetime.date.fromisoformat(str(v.get("since", ""))[:10])).days
        except ValueError:
            continue
        if age < days:
            continue
        p = archive_path or os.path.join(ROOT, "data", "archive", f"videos-{str(v.get('since'))[:4]}.json")
        arc = _load(p, {"videos": {}})
        arc["videos"][slug] = v
        _save(p, arc)
        hist = v.get("history") or []
        stub = {k: x for k, x in v.items() if k in ("name", "product", "kind", "title", "step", "since", "note",
                                                    "youtube_id", "film_id", "short_id", "topic_urls")
                or k.endswith("tag") or k.endswith("tags")}
        stub["history"] = hist[:1] + [h for h in hist[1:] if h.endswith((" film_review", " upload"))][-2:]
        stub["archived"] = os.path.relpath(p, ROOT)
        st["videos"][slug] = stub
        n += 1
    for v in (st.get("videos") or {}).values():  # a video being made keeps only its recent history
        if isinstance(v.get("history"), list) and len(v["history"]) > 300:
            v["history"] = v["history"][:1] + v["history"][-299:]
    return n


def rotate(today=None, root=None):
    """Trims the growing files. Returns a list of plain notes of what changed."""
    root = root or ROOT
    d = lambda *p: os.path.join(root, "data", *p)  # noqa: E731
    notes = []
    study = d("study")
    if os.path.isdir(study):
        weekly = sorted(f for f in os.listdir(study) if re.fullmatch(r"\d{4}-\d\d-\d\d\.json", f))
        for f in weekly[:-12]:
            os.remove(os.path.join(study, f))
            notes.append(f"removed old study notes {f}")
    for name in ("thumb_lessons.json", "title_lessons.json", "short_lessons.json"):
        x = _load(d(name), None)
        if isinstance(x, list) and _save(d(name), trim_lessons(x)):
            notes.append(f"trimmed {name}")
    led = _load(d("videos.json"), None)
    if isinstance(led, dict) and isinstance(led.get("lessons"), list):
        led["lessons"] = trim_lessons(led["lessons"])
        if _save(d("videos.json"), led):
            notes.append("trimmed the viewers' lessons")
    log = _load(d("doctor_log.json"), None)
    if isinstance(log, dict) and isinstance(log.get("visits"), list) and len(log["visits"]) > 200:
        log["visits"] = log["visits"][-200:]
        _save(d("doctor_log.json"), log)
        notes.append("trimmed the doctor's log")
    ch = d("policies", "CHANGES.md")
    if os.path.exists(ch):
        text = open(ch, encoding="utf-8").read()
        parts = re.split(r"(?=\n## )", text)
        if len(parts) > 40:
            open(ch, "w", encoding="utf-8").write("".join(parts[:1] + parts[-40:]))
            notes.append("trimmed the policy change log")
    reach = _load(d("reach.json"), None)
    if isinstance(reach, dict) and isinstance(reach.get("videos"), dict):
        cut = ((today or datetime.date.today()) - datetime.timedelta(days=400)).isoformat()
        for vid, days in reach["videos"].items():
            for day in [k for k in days if k < cut]:
                days.pop(day)
        if _save(d("reach.json"), reach):
            notes.append("trimmed reach days older than 400")
    pb = _load(d("playbook.json"), None)
    if isinstance(pb, dict):
        from studio import rulebook
        if rulebook.compact(pb, today=today) and _save(d("playbook.json"), pb):
            notes.append("compacted the playbook's old rules")
    return notes


def main(dry=False):
    gone = []
    try:
        gone = releases(dry=dry)
    except Exception as e:
        print(f"[cleanup] releases: {type(e).__name__} {e}", flush=True)
    notes = [] if dry else rotate()
    print(f"[cleanup] releases deleted: {len(gone)}; files: {notes or 'nothing to trim'}", flush=True)
    return gone, notes


if __name__ == "__main__":
    main(dry="--dry" in sys.argv)
