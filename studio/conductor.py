"""The conductor: runs the studio on its own every few minutes and talks to the owner on Telegram.

Each run (GitHub Actions, every 10 minutes):
  1. reads new Telegram messages from the owner and acts on commands,
  2. checks the jobs it started (research, writing, casting, painting, picking, cutting) and moves each video to its
     next step when a job finishes, or tells the owner when one fails,
  3. saves its state in data/state.json and a readable status page in data/STATUS.md.

A long video goes: research -> write -> (owner approves script) -> cast (owner picks faces/voices if new people)
-> paint -> pick -> cut -> (owner approves film) -> upload (Stage 8) -> done.
A Short of its own (kind "doc_short"): research -> doc_write -> doc_prepare -> doc_cut -> (owner approves) -> Shorts calendar -> done.
Approve uploads and publishes (owner, 26 Dec 2026, asked again: "I want it to upload, not me"); nothing goes up without it.

Owner commands (Telegram):
  /help                       this list
  /status                     where every video is
  /topics                     find new story ideas
  /pick 3                     make a video about idea 3
  /make Name | Product        make a video about someone you choose
  /approve                    approve what is waiting (script, cast or film)
  /change <what to change>    changes to the waiting script or film; for a film it asks which part (film,
                              Short, thumbnail, title, description, or everything) - or name them:
                              /change [thumb,title] the words are too small
  /cast tony 2 1              for character tony: face 2, voice 1 (1-6 faces, 1-3 voices)
  /cast tony 2                drawn (cartoon) films: voice 2 for tony (no faces to pick)
  /thumb 2                    use thumbnail option 2 for the waiting film
  /tools                      AI tools worth an honest Short
  /toolshort N|name           make that Short
  /retry                      run a waiting retry now
  /queue                      videos waiting to be started
  /shorts                     the Shorts calendar
  /publish                    make the last uploaded film and its Short public
  /build <idea>               have the studio build itself a new feature (a graphic, gesture, effect, sound, prop or
                              scene transition)
  /stop                       stop the current video
  /takedown Name | reason     a real person asked to be removed (or a fact is wrong): their videos go private on
                              YouTube, waiting Shorts are cancelled, and they are never covered again
  /pause  /resume             pause or resume the whole studio
  /site                       the link to the studio website (every message also has an "Open the studio" button)
"""
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import notify  # noqa: E402

STATE = os.path.join(ROOT, "data", "state.json")
REPO = os.environ.get("GITHUB_REPOSITORY", "niktailnest-collab/the-money-machine")
NOW = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0, tzinfo=None).isoformat() + "Z"
SITE = "https://niktailnest-collab.github.io/the-money-machine/"  # the owner's studio website (site/, GitHub Pages)
SITE_DIRTY = {"on": False}  # something new to review: rebuild the website at the end of this round
# the longest a step's run may take (its workflow's own limits): past this + 1 h it is cancelled and retried
STEP_TIMEOUT_H = {"inspect": 3, "draft": 13, "judge": 6, "write": 6, "thumb_plan": 6, "thumb_paint": 13, "thumb_make": 2,
                  "research": 6, "cast": 13, "paint": 13, "pick": 2, "cut": 6, "upload": 2, "short_upload": 2, "clip": 6,
                  "doc_write": 6, "doc_prepare": 4, "doc_paint": 13, "doc_cut": 7, "doc_watch": 6, "doc_draft": 17}


# ---------------------------------------------------------------- small helpers
def load_state():
    if os.path.exists(STATE):
        return json.load(open(STATE))
    return {"videos": {}, "offset": 0, "paused": False, "current": None, "topics": []}


def save_state(st):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    json.dump(st, open(STATE, "w"), indent=1, ensure_ascii=False)
    lines = ["# Studio status", "", f"Paused: {'yes' if st['paused'] else 'no'}", ""]
    for slug, v in st["videos"].items():
        lines.append(f"- **{v.get('title', slug)}** ({slug}): {v['step']} since {v.get('since', '?')}"
                     + (f" - waiting for: {v['waiting']}" if v.get("waiting") else ""))
    open(os.path.join(ROOT, "data", "STATUS.md"), "w").write("\n".join(lines) + "\n")


ANSWERING = {"on": False}  # True while replying to the owner's own command
IMPORTANT = ("🎬", "📺", "📱", "❌", "⚠️", "🛑", "🗓️")  # finished film/Short, on YouTube, needs the owner, something broke


def say(text):
    """Owner, 15 Dec 2026: only updates when something is done or needs them. Progress chatter goes to the log only
    (unless the owner asked something, or chose to review everything)."""
    from studio.secrets_scan import redact
    print("[telegram]", redact(text[:200]).replace("\n", " "), flush=True)
    if not ANSWERING["on"] and not owner_reviews_all() and not text.lstrip().startswith(IMPORTANT):
        return
    notify.telegram(text, button=("Open the studio", SITE))


def gh(*args, check=True):
    r = subprocess.run(["gh", *args], capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"gh {' '.join(args[:3])}: {r.stderr[-300:]}")
    return r.stdout


def step_cmd(script, *args):
    """ops/STEP for studio_step.yml: the script and its arguments as JSON (run without a shell, so names and
    notes from the web or the owner can never be run as commands)."""
    write_file("ops/STEP", json.dumps([script, *[str(a) for a in args]], ensure_ascii=False) + f"\n# {NOW}\n")


def write_file(path, text):
    p = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w").write(text)


def _git(*a):
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).returncode


def merge_driver():
    """Registers the JSON merge driver (studio/jsonmerge.py, used for data/**/*.json by .gitattributes): two
    workflows' changes to the same file are merged key by key instead of one side's lines winning whole."""
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jsonmerge.py")
    _git("config", "merge.mmjson.name", "JSON merge by key")
    _git("config", "merge.mmjson.driver", f'"{sys.executable}" "{script}" %O %A %B')


def _git_show(rev, f):
    r = subprocess.run(["git", "show", f"{rev}:{f}"], cwd=ROOT, capture_output=True)
    return r.stdout if r.returncode == 0 else None


def commit_push(msg):
    """Commit and push, surviving other workflows pushing at the same time. JSON files both sides changed are
    merged key by key (studio/jsonmerge.py); for anything else our own change wins for the lines both touched (the
    conductor's state is the source of truth); a rebase is never left half-done."""
    _git("add", "-A", "data", "episodes", "kaggle/RUN", "ops")
    if not _git("diff", "--cached", "--quiet"):
        return
    _git("commit", "-qm", msg)
    try:
        merge_driver()
    except Exception as e:
        print(f"[conductor] merge driver: {type(e).__name__}", flush=True)
    for attempt in range(5):
        if _git("pull", "--rebase", "-q", "-X", "theirs") != 0:  # (in a rebase "theirs" = our local commit)
            _git("rebase", "--abort")
            # keep all our unpushed changes (files written AND files deleted), take everything else from GitHub,
            # and commit our changes again on top
            ns = subprocess.run(["git", "diff", "--name-status", "--no-renames", "@{u}...HEAD"], cwd=ROOT,
                                capture_output=True, text=True).stdout.splitlines()
            gone = [ln.split("\t", 1)[1] for ln in ns if ln.startswith("D")]
            mine = [ln.split("\t", 1)[1] for ln in ns if ln and not ln.startswith("D")]
            saved = {f: open(os.path.join(ROOT, f), "rb").read() for f in mine if os.path.exists(os.path.join(ROOT, f))}
            base_rev = subprocess.run(["git", "merge-base", "@{u}", "HEAD"], cwd=ROOT, capture_output=True,
                                      text=True).stdout.strip()
            _git("fetch", "-q")
            _git("reset", "-q", "--hard", "origin/main")
            from studio import jsonmerge
            for f, b in saved.items():
                if f.endswith(".json") and f.startswith("data/"):  # both changed it: merge key by key
                    theirs = _git_show("origin/main", f)
                    if theirs is not None:
                        base = _git_show(base_rev, f) if base_rev else None
                        m = jsonmerge.merge_texts((base or b"").decode("utf-8", "replace"),
                                                  theirs.decode("utf-8", "replace"), b.decode("utf-8", "replace"))
                        if m is not None:
                            b = m.encode("utf-8")
                os.makedirs(os.path.dirname(os.path.join(ROOT, f)), exist_ok=True)
                open(os.path.join(ROOT, f), "wb").write(b)
            for f in gone:
                if os.path.exists(os.path.join(ROOT, f)):
                    _git("rm", "-q", "--", f)
            _git("add", "-A", *saved)
            if not _git("diff", "--cached", "--quiet"):
                return
            _git("commit", "-qm", msg + " (re-applied after a conflict)")
        if _git("push", "-q") == 0:
            return
        time.sleep(5 + 5 * attempt)
    print("[conductor] could not push this round; it will be pushed with the next one", flush=True)


def dispatch(workflow):
    """Start a workflow (files it reads were committed and pushed just before)."""
    t0 = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    known = {r["databaseId"] for r in json.loads(gh("run", "list", "--repo", REPO, "--workflow", workflow, "--limit",
                                                       "10", "--json", "databaseId"))}
    gh("workflow", "run", workflow, "--repo", REPO, "--ref", "main")
    for _ in range(12):  # the new run appears within a few seconds; never take an older one
        time.sleep(5)
        runs = json.loads(gh("run", "list", "--repo", REPO, "--workflow", workflow, "--limit", "10", "--json",
                             "databaseId,createdAt,event"))
        new = [r for r in runs if r["databaseId"] not in known and r["event"] == "workflow_dispatch"
               and r["createdAt"] >= t0[:17]]
        if new:
            return min(new, key=lambda r: r["createdAt"])["databaseId"]
    # GitHub was slow to list it: it was started, so never start it again - follow it once it appears
    return f"pending:{workflow}|{t0}|{','.join(str(k) for k in sorted(known))}"


def run_status(run_id):
    if str(run_id).startswith("pending:"):  # a run we started but couldn't see yet
        workflow, t0, known = str(run_id)[len("pending:"):].split("|", 2)
        known = {int(k) for k in known.split(",") if k}
        runs = json.loads(gh("run", "list", "--repo", REPO, "--workflow", workflow, "--limit", "10", "--json",
                             "databaseId,createdAt,event,status,conclusion"))
        new = [r for r in runs if r["databaseId"] not in known and r["event"] == "workflow_dispatch"
               and r["createdAt"] >= t0[:17]]
        if not new:
            return "queued", None  # (the step's time limit still applies: never waits forever)
        r = min(new, key=lambda r: r["createdAt"])
        return r["status"], r.get("conclusion")
    r = json.loads(gh("run", "view", str(run_id), "--repo", REPO, "--json", "status,conclusion"))
    return r["status"], r.get("conclusion")


def latest_release(prefix, since=None):
    """Newest release named exactly <prefix>-<number> (or -r<number>), made after `since` if given - so another
    video whose name starts the same way, or an older run, is never picked up by mistake."""
    rels = json.loads(gh("release", "list", "--repo", REPO, "--limit", "100", "--json", "tagName,createdAt"))
    rels = [r for r in rels if re.fullmatch(re.escape(prefix) + r"-r?\d+", r["tagName"])
            and (not since or r["createdAt"] >= since)]
    return max(rels, key=lambda r: r["createdAt"])["tagName"] if rels else None


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40]


def set_step(v, step, run=None, waiting=None):
    if waiting != v.get("waiting") or step != v.get("step"):
        SITE_DIRTY["on"] = True
    v.update({"step": step, "since": NOW, "run": run, "waiting": waiting})
    v.setdefault("history", []).append(f"{NOW} {step}")


# ---------------------------------------------------------------- starting each step
def start_research(st, slug, deepen=False):
    v = st["videos"][slug]
    if v.get("kind") == "tool_short":
        step_cmd("tool_shorts.py", "research", v["name"], slug)
    else:
        step_cmd("research.py", "dossier", v["name"], v["product"], slug, *([deepen if isinstance(deepen, str) else "deepen"] if deepen else []))
    commit_push(f"Conductor: research {slug}")
    set_step(v, "research", dispatch("studio_step.yml"))


def start_write(st, slug, notes=""):
    v = st["videos"][slug]
    v["notes"] = notes
    if documentary(v):
        start_doc(st, slug, "doc_write")
        return
    notes = notes.replace('"', "'")
    if v.get("kind") == "tool_short":
        tool = ("tool_shorts.py", "write")
    else:  # research v2 -> screenwriter v2 (docs/REBUILD_PLAN.md); older research keeps the old writer
        rp = os.path.join(ROOT, "episodes", slug, "research.json")
        v2 = os.path.exists(rp) and json.load(open(rp)).get("version") == 2
        tool = ("screenwriter.py",) if v2 else ("longform.py",)
        if v2:  # drafted on the Kaggle GPU (our own model, no daily limit), then judged online (step "judge")
            start_kaggle(st, slug, "write")
            return
    step_cmd(*tool, slug, notes)
    commit_push(f"Conductor: write {slug}")
    set_step(v, "write", dispatch("studio_step.yml"))


def todays_look():
    """The look a film gets that starts now (data/settings.json)."""
    p = os.path.join(ROOT, "data", "settings.json")
    return (json.load(open(p)).get("look") if os.path.exists(p) else None) or "cartoon"


def documentary(v):
    """Is this film made as a documentary (identity/README.md, studio/doc.py)? The look new films get is data/settings.json
    "look" (owner, 25 Dec 2026: the next 2-3 long films in the new look, then their results decide); a film keeps its own."""
    if v.get("kind") == "doc_short":  # (a Short of its own is drawn by the story engine only)
        v["look"] = "story"
        return True
    if v.get("kind", "long") != "long":
        return False
    if "look" not in v:
        if any(" doc_" in h for h in v.get("history", [])):  # (begun as a documentary before looks were noted: it stays what it was)
            v["look"] = "documentary"
        elif v.get("film_tag") or v.get("kaggle_tag") or v.get("cast_tag"):  # (a film already made in the earlier look)
            v["look"] = "cartoon"
            return False
        else:
            v["look"] = todays_look()
    return v["look"] in ("documentary", "story")


def doc_print(slug):
    """A fingerprint of what is said and shown, to notice a script that was changed after it was recorded."""
    p = os.path.join(ROOT, "episodes", slug, "doc.json")
    if not os.path.exists(p):
        return ""
    d = json.load(open(p, encoding="utf-8"))
    return hashlib.sha1(json.dumps([d.get("chapters"), d.get("short")], sort_keys=True).encode()).hexdigest()[:12]


def start_doc(st, slug, step):
    """One step of a documentary: script -> voice, pages, plan -> pictures on the GPU -> cut."""
    v = st["videos"][slug]
    if step == "doc_watch":
        start_kaggle(st, slug, "brain", lines="watch", shots=v["film_tag"])
        return
    if step == "doc_draft":  # the studio's own pen: the same writer on Kaggle's graphics cards, going on where the last one stopped
        start_kaggle(st, slug, "brain", lines="write")
        return
    documentary(v)  # (notes the look of a film that has none yet, so that a later change of settings never touches it)
    if step == "doc_paint":
        start_kaggle(st, slug, "doc")
        return
    if step == "doc_cut" and v.get("look") == "story":  # drawn by the story engine (reel/), directed by a free AI
        write_file("episodes/REEL", f"{slug}\nai\nfilm\n# {NOW}\n")
        commit_push(f"Conductor: {STEP_WORDS[step]}, {slug}")
        set_step(v, step, dispatch("reel.yml"))
        return
    if step == "doc_write":
        rd = v.get("doc_redo") or {}
        step_cmd("doc_write.py", slug, v.get("notes", ""), *([",".join(rd["parts"])] if rd.get("parts") else []))
        wf = "studio_step.yml"
    else:
        if step == "doc_prepare":
            v["doc_said"] = doc_print(slug)
        write_file("episodes/DOC" if step == "doc_prepare" else "episodes/DOCCUT", f"{slug}\n# {NOW}\n")
        wf = "doc_prepare.yml" if step == "doc_prepare" else "doc_cut.yml"
    commit_push(f"Conductor: {STEP_WORDS[step]}, {slug}")
    set_step(v, step, dispatch(wf))


def doc_done(st, slug):
    """A step of a documentary finished: on to the next."""
    v, d = st["videos"][slug], os.path.join(ROOT, "episodes", slug)
    if v["step"] == "doc_draft":
        # our own model drafts, the better free AIs check: its source check found 3 of 13 known mistakes, so none of its lines counts as checked
        take_draft(st, slug)
        start_doc(st, slug, "doc_write")
        return
    if v["step"] == "doc_write":
        log = json.load(open(os.path.join(d, "doc_log.json")))
        sb = json.load(open(os.path.join(d, "storyboard.json"), encoding="utf-8"))
        v["title"] = sb.get("title", slug)
        if log.get("problems"):
            v["auto_rewrites"] = v.get("auto_rewrites", 0) + 1
            if v["auto_rewrites"] < 3 and v.get("kind") == "doc_short" and film_needs_pen(st):  # (its next try waits until the film has its shot plan)
                v["retry_step"], v["retry_at"] = "doc_write", NOW
                set_step(v, "waiting_retry")
                return
            if v["auto_rewrites"] < 3:  # (it keeps its best version and works on the weak chapters)
                start_doc(st, slug, "doc_write")
                return
            if v.get("kind") != "doc_short":
                say(f"⚠️ {v['title']}: after 3 rewrites the script still doesn't meet the quality bar, so I've stopped it rather "
                    "than make a weak film. The studio goes on with the next story.")
            v["note"] = "script quality bar not met after 3 rewrites: " + "; ".join(log["problems"])[:150]
            set_step(v, "stopped")
            if v.get("kind") != "doc_short":
                next_story(st)
            return
        rd = v.pop("doc_redo", None) or {}
        if rd.get("parts") and set(rd["parts"]) <= {"title", "desc"}:
            say(f"🔤 New title: {v['title']}\n👉 Approve, or Make it again: {SITE}")
            set_step(v, "film_review", waiting="your OK on the film")
            return
        start_doc(st, slug, "doc_prepare")
    elif v["step"] == "doc_prepare":
        if not os.path.exists(os.path.join(d, "jobs.json")):
            raise RuntimeError("the prepare step left no jobs.json")
        long = short_too_long(d)
        if long and v.get("short_cuts", 0) < 2:  # (measured on the recording itself: a Short is always under 60 seconds)
            v["short_cuts"] = v.get("short_cuts", 0) + 1
            v["notes"], v["doc_redo"] = f"The Short is {long:.0f} seconds long when spoken. It must be under 60: tell the same thing in at most {int(135 * 52 / long)} words.", {"parts": ["short"]}
            start_doc(st, slug, "doc_write")
            return
        # (a Short of its own is drawn by the story engine alone: nothing to paint)
        start_doc(st, slug, "doc_cut" if v.get("kind") == "doc_short" and not os.path.exists(os.path.join(d, "board.json")) else "doc_paint")
    elif v["step"] == "doc_paint":
        tag = latest_release(f"kaggle-doc-{slug}", v.get("since"))
        if not tag:
            v.pop("_succeeded", None)
            count_failure(v, slug)
            return
        v["kaggle_tag"] = tag
        v["kaggle_tags"] = [t for t in v.get("kaggle_tags", []) if t != tag] + [tag]
        if v.get("doc_said") != doc_print(slug) and v.get("doc_again", 0) < 2:  # (corrected while the pictures were
            v["doc_again"] = v.get("doc_again", 0) + 1                        # being made: record and plan it again)
            print(f"[conductor] {slug}: the script changed after it was recorded, recording it again", flush=True)
            start_doc(st, slug, "doc_prepare")
            return
        start_doc(st, slug, "doc_cut")
    elif v["step"] == "doc_cut":
        tag, thumbs = latest_release(f"film-{slug}", v.get("since")), latest_release(f"thumbs-{slug}", v.get("since"))
        alone = v.get("kind") == "doc_short"  # (no thumbnails: YouTube takes a Short's cover from the video)
        if not tag or not (thumbs or alone):
            v.pop("_succeeded", None)
            count_failure(v, slug)
            return
        v["film_tag"] = tag
        if thumbs:
            v["thumbs_tag"] = thumbs
        if own_eyes() and not alone:  # every shot is watched on the Kaggle GPU by our own vision AI (no daily limit), then it is decided
            start_doc(st, slug, "doc_watch")
            return
        after_cut(st, slug)
    elif v["step"] == "doc_watch":
        tag = latest_release(f"kaggle-brain-{slug}", v.get("since"))
        seen = read_release_json(tag, "out/watch.json") if tag else None
        if not seen:
            v.pop("_succeeded", None)
            count_failure(v, slug)
            return
        from studio import watch
        rp = os.path.join(d, "doc_report.json")
        rep = json.load(open(rp))
        jobs = {j["id"]: j for j in json.load(open(os.path.join(d, "jobs.json")))["jobs"]}
        hide, redo, told = [], set(rep.get("redo") or []), []
        for which in ("film", "short"):
            w = seen.get(which)
            if not w:
                told.append(f"the {which} could not be watched")
                continue
            r, h, t = watch.meaning(w)
            redo, hide, told = redo | {j for j in r if jobs.get(j, {}).get("type") == "scene"}, hide + h, told + t
        rep.update(redo=sorted(redo), notes=(rep.get("notes") or []) + told, watched=[{k: w.get(k) for k in ("which", "shots", "looked_at", "by", "faults", "notes")} for w in seen.values()])
        json.dump(rep, open(rp, "w"), indent=1, ensure_ascii=False)
        hp = os.path.join(d, "hide.json")
        old = json.load(open(hp)) if os.path.exists(hp) else []
        new = [h for h in hide if h not in old]
        if new:  # (the cutting room takes these texts off, or puts them on a darker strip)
            json.dump(old + new, open(hp, "w"), indent=1)
        after_cut(st, slug, texts=bool(new))


def short_too_long(d):
    """Seconds of the recorded Short if it is over the limit, else 0."""
    from studio import doc
    try:
        s = float((json.load(open(os.path.join(d, "cut.json"))).get("short") or {}).get("total") or 0)
    except (OSError, ValueError):
        return 0
    return s if s > doc.SHORT_MAX_S else 0


def own_eyes():
    try:
        return bool(json.load(open(os.path.join(ROOT, "data", "settings.json"))).get("own_eyes"))
    except (OSError, ValueError):
        return False


def read_release_json(tag, name):
    """One JSON file out of a Kaggle job's published outputs (None when it isn't there)."""
    import tempfile
    import zipfile
    with tempfile.TemporaryDirectory() as t:
        try:
            gh("release", "download", tag, "--repo", REPO, "-p", "outputs.zip", "-D", t, "--clobber")
            with zipfile.ZipFile(os.path.join(t, "outputs.zip")) as z:
                return json.loads(z.read(name))
        except (OSError, KeyError, ValueError, zipfile.BadZipFile, subprocess.SubprocessError, RuntimeError):
            return None


def take_draft(st, slug):
    """What the studio's own pen wrote on Kaggle, put in its place as a draft."""
    import tempfile
    import zipfile
    tag = latest_release(f"kaggle-brain-{slug}", st["videos"][slug].get("since"))
    got = []
    with tempfile.TemporaryDirectory() as t:
        try:
            gh("release", "download", tag, "--repo", REPO, "-p", "outputs.zip", "-D", t, "--clobber")
            with zipfile.ZipFile(os.path.join(t, "outputs.zip")) as z:
                names = set(z.namelist())
                for f in ("doc_progress.json",):
                    if f"out/episode/{f}" in names:
                        P = json.loads(z.read(f"out/episode/{f}"))  # (half a file never replaces a whole one)
                        for ls in (P.get("chapters") or {}).values():
                            for ln in ls:
                                ln.pop("checked", None)
                        for k in ("judge", "judged", "best", "first"):
                            P.pop(k, None)
                        data = json.dumps(P, indent=1, ensure_ascii=False).encode()
                        os.makedirs(os.path.join(ROOT, "episodes", slug), exist_ok=True)
                        open(os.path.join(ROOT, "episodes", slug, f), "wb").write(data)
                        got.append(f)
        except (OSError, KeyError, ValueError, TypeError, zipfile.BadZipFile, subprocess.SubprocessError, RuntimeError) as e:
            print(f"[conductor] {slug}: the draft from {tag} couldn't be read ({type(e).__name__})", flush=True)
    if got:
        commit_push(f"Conductor: script for {slug} written on Kaggle ({tag})")
    return bool(got)


def google_was_out(v):
    """Had Google's free allowance run out while this was being researched?"""
    p = os.path.join(ROOT, "data", "ai_exhausted.json")
    try:
        x = json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return x.get("at", "") >= (v.get("history") or [""])[0][:20] and any(t.startswith("gemini") for t in x.get("tried") or [])


def own_pen_free(v, slug=""):
    """May the script go on on Kaggle's graphics cards? Only when Google's better writer had two fresh days and didn't finish: in its trial of
    26 Dec 2026 our own model wrote too short, invented moments and found 3 of 13 known mistakes. Then up to three times a story, and not
    while the week's graphics hours are used up."""
    two_days = (datetime.datetime.strptime(NOW[:19], "%Y-%m-%dT%H:%M:%S") - datetime.timedelta(hours=44)).strftime("%Y-%m-%dT%H:%M:%SZ")
    if v.setdefault("script_since", NOW) > two_days:
        return False
    try:  # (a script that is as good as finished isn't handed to the weaker writer for the sake of its Short or its title)
        if json.load(open(os.path.join(ROOT, "episodes", slug, "doc_progress.json"), encoding="utf-8"))["best"]["mark"] >= 6.4:
            return False
    except (OSError, ValueError, KeyError, TypeError):
        pass
    p = os.path.join(ROOT, "data", "kaggle_quota.json")
    at = json.load(open(p)).get("at", "") if os.path.exists(p) else ""
    day = (datetime.datetime.strptime(NOW[:19], "%Y-%m-%dT%H:%M:%S") - datetime.timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return v.get("own_pen", 0) < 3 and at < day


def after_cut(st, slug, texts=False):
    """The film is cut and watched: paint something again, cut once more, or show it to the owner."""
    v, d = st["videos"][slug], os.path.join(ROOT, "episodes", slug)
    rep = json.load(open(os.path.join(d, "doc_report.json")))
    still = rep.get("moving", 0) < min(3, rep.get("meant_to_move", sum(bool(j.get("animate")) for j in json.load(
        open(os.path.join(d, "jobs.json")))["jobs"])))  # (hardly any scene moves: that part of the picture job failed)
    if rep.get("redo") and int(v.get("doc_repaired") or 0) < 2 or still and not v.get("doc_repaired"):  # twice: what the watcher objected to is painted
        from studio import doc                                    # again and what didn't move is tried again
        v["doc_repaired"] = int(v.get("doc_repaired") or 0) + 1
        again = doc.reseed(slug, rep["redo"], ROOT) if rep.get("redo") else 0
        if again or still:
            print(f"[conductor] {slug}: repair round ({len(rep.get('redo') or [])} scene(s) again"
                  f"{', moving scenes missing' if still else ''})", flush=True)
            start_doc(st, slug, "doc_paint")
            return
    if texts and v.get("doc_recut", 0) < 2:
        v["doc_recut"] = v.get("doc_recut", 0) + 1
        start_doc(st, slug, "doc_cut")
        return
    alone = v.get("kind") == "doc_short"
    left = [f"• {x}" for x in (rep.get("gate") or []) + ([] if alone else [f"the Short: {y}" for y in rep.get("short_gate") or []]) + (rep.get("notes") or [])][:8]
    try:
        x = (json.load(open(os.path.join(d, "doc.json"), encoding="utf-8")).get("short") or {}).get("stranger") or {}
        if x and not x.get("ok"):  # (said openly instead of hidden)
            left.append(f"• the Short: a viewer who sees nothing else wasn't fully satisfied ({'; '.join(x.get('problems') or [])[:220]})")
    except (OSError, ValueError):
        pass
    send_review(v, slug, "\n".join(left))


def start_kaggle(st, slug, job, lines="", shots="", fetch=False):
    """fetch=True: the Kaggle notebook already finished (only publishing its outputs failed): publish, don't rerun."""
    v = st["videos"][slug]
    write_file("kaggle/RUN", f"{job}\n{slug}\n{lines}\n{shots}\n{'fetch' if fetch else ''}\n")
    v["kaggle_args"] = [job, lines, shots]  # a retry repeats exactly this job (not a whole new film)
    commit_push(f"Conductor: Kaggle {job} for {slug}")
    set_step(v, {"cast": "cast", "thumb": "thumb_paint", "write": "draft", "inspect": "inspect", "doc": "doc_paint", "brain": "doc_draft" if lines == "write" else "doc_watch"}.get(job, "paint"),
             dispatch("kaggle_run.yml"))


def start_inspect(st, slug):
    """The final inspector on the Kaggle GPU (studio/inspector.py): the film, its Short and its thumbnails."""
    v = st["videos"][slug]
    v["inspect_round"] = v.get("inspect_round", 0) + 1
    start_kaggle(st, slug, "inspect", lines=v["film_tag"], shots=v.get("thumbs_tag") or "")


def start_remake(st, slug, parts, note, quiet=False):
    """Make it again - only the parts the owner chose (studio/remake.py). quiet: a retry (the owner was told)."""
    from studio import remake
    v = st["videos"][slug]
    parts = [p for p in parts if p in remake.PARTS]
    if parts and documentary(v):
        if not quiet:
            say(f"✏️ Redoing {', '.join(remake.PARTS[p] for p in parts)}" + (f" for your note: \"{note[:200]}\"" if note else "") +
                ". What stays good is kept; the link comes again when it's ready.")
        v["notes"], v["doc_redo"] = note, {"parts": parts, "note": note}
        v["prev_thumbs_tag"] = v.get("thumbs_tag")
        for k in ("doc_repaired", "doc_recut", "auto_rewrites"):
            v.pop(k, None)
        start_doc(st, slug, "doc_write")
        return
    if not parts:  # (an odd button or command: never a crash, never a guess)
        say("Which part should be made again? The film, the Short, the thumbnail, the title or the description.")
        return
    names = ", ".join(remake.PARTS[p] for p in parts)
    if "all" in parts:  # everything fresh: new staging, sets, voices, cut and thumbnails (the script stays)
        say(f"♻️ Making {v.get('title', slug)} again from the start (new scenes, pictures and cut). "
            "It takes most of a day; the link comes as usual.")
        v["notes"] = note
        _adopt_one(st, {"restart": slug, "step": "draft", "fresh": True})
        return
    v["remake"] = {"parts": parts, "note": note}
    v.pop("redo_missing", None)
    if not quiet:
        say(f"✏️ Redoing {names}" + (f" for your note: \"{note[:200]}\"" if note else "") + ". The link comes again "
            "when it's ready.")
    if {"title", "desc", "short", "thumb"} & set(parts):
        step_cmd("remake.py", slug, ",".join(parts), note or "make it better")
        commit_push(f"Conductor: redo {names} of {slug}")
        set_step(v, "remake", dispatch("studio_step.yml"))
    else:
        remake_next(st, slug)


def remake_next(st, slug):
    """After the text parts: the film, the Short (a new cut) or the thumbnails; title/description only -> review."""
    v = st["videos"][slug]
    rm = v.pop("remake", None) or {}
    parts, note = rm.get("parts", []), rm.get("note", "")
    v["inspect_round"] = 1  # (one final check of the new version)
    if "thumb" in parts:  # (the next cut is followed by new thumbnails; or they're made right now)
        v["prev_thumbs_tag"] = v.pop("thumbs_tag", None) or v.get("prev_thumbs_tag")
    if "film" in parts:
        from studio import writer
        got = writer.revise(slug, note or "Make the weakest scenes clearer and livelier; keep every fact.")
        lines, shots = got[0], got[1]
        if lines or shots:
            start_kaggle(st, slug, "film", lines=",".join(lines) or "none", shots=",".join(shots) or "none")
        else:
            start_cut(st, slug)
        return
    if "short" in parts:
        try:  # the Short has new lines of its own: voice them first (no new pictures), then cut
            own = json.load(open(os.path.join(ROOT, "episodes", slug, "remake.json"))).get("trailer", {}).get("own_lines")
        except Exception:
            own = None
        if own:
            start_kaggle(st, slug, "film", lines=",".join(own), shots="none")
        else:
            start_cut(st, slug)  # (the trailer is drawn again from its new moments)
        return
    if "thumb" in parts:
        start_thumb_plan(st, slug)
        return
    try:
        r = json.load(open(os.path.join(ROOT, "episodes", slug, "remake.json")))
        say(f"🔤 New title: {r.get('title')}\n📝 New description: {(r.get('description') or '')[:600]}\n"
            f"👉 Approve, or Make it again: {SITE}")
    except Exception:
        say(f"🔤 The new title and description are ready. 👉 {SITE}")
    set_step(v, "film_review", waiting="your OK on the film")


def send_review(v, slug, note=""):
    """The film goes to the owner: the link, the thumbnails, and in plain words anything still not right."""
    again = v.pop("recut_after", None)
    if again:  # a drawing fix arrived while this version was being made: redraw before the owner sees it
        v["inspect_round"] = 1
        if isinstance(again, str):
            say(again)
        start_cut({"videos": {slug: v}}, slug)  # (start_cut only reads this one video)
        return
    d = os.path.join(ROOT, "episodes", slug)
    tag = v["film_tag"]
    try:  # (the title it will have, not the working title)
        v["title"] = json.load(open(os.path.join(d, "storyboard.json"), encoding="utf-8")).get("title") or v.get("title", slug)
    except (OSError, ValueError):
        pass
    try:
        ch = json.load(open(os.path.join(d, "thumb_choice.json"))) if v.get("kind") != "doc_short" else {}
        if ch:
            say(f"🖼 Thumbnails ready (AI pick: {ch['chosen']} - {ch['judge'].get('why', '')}):\n"
            f"https://github.com/{REPO}/releases/tag/{v.get('thumbs_tag')}\n"
            + "\n".join(f"{o['n']}. {o.get('layout') or 'idea'}: {o.get('words') or '(no text)'}" for o in ch["options"]))
    except Exception as e:
        print(f"[conductor] thumbnail summary: {e}", flush=True)
    say((f"📱 {v.get('title', slug)}: a Short of its own is ready to watch.\n" if v.get("kind") == "doc_short" else
         f"🎬 {v.get('title', slug)} is ready to watch: the film, its Short, thumbnails and description.\n")
        +
        f"👉 Watch and approve it here (ready in a few minutes): {SITE}\n"
        f"(originals: https://github.com/{REPO}/releases/tag/{tag})"
        + (f"\n\n🔎 The final check noticed (it couldn't fix these by itself):\n{note}\nYou decide: Approve, "
           "Make it again, or No." if note else "\n🔎 The final check found nothing to fix."))
    set_step(v, "film_review", waiting="your OK on the Short" if v.get("kind") == "doc_short" else "your OK on the film")


def start_pick(st, slug, tag):
    v = st["videos"][slug]
    v["kaggle_tag"] = tag
    write_file("episodes/PICK", f"{slug}\n{tag}\n\n\n# {NOW}\n")
    commit_push(f"Conductor: pick takes for {slug}")
    set_step(v, "pick", dispatch("film_pick.yml"))


def start_cut(st, slug):
    v = st["videos"][slug]
    tags = " ".join(v.get("kaggle_tags", [v["kaggle_tag"]]))
    write_file("episodes/CUT", f"{slug}\n{tags}\n# {NOW}\n")
    commit_push(f"Conductor: cut {slug}")
    set_step(v, "cut", dispatch("film_cut.yml"))


def start_short_upload(st, slug):
    """The Short's own upload, an hour or more after its film (studio/upload.py keeps the gap itself too)."""
    v = st["videos"][slug]
    write_file("episodes/UPLOAD", f"{slug}\n{v['film_tag']}\n{v.get('thumbs_tag', '')}\n# {NOW}\n")
    commit_push(f"Conductor: upload the Short of {slug}")
    set_step(v, "short_upload", dispatch("film_upload.yml"))


def start_thumb_plan(st, slug):
    v = st["videos"][slug]
    step_cmd("thumb_plan.py", slug)
    commit_push(f"Conductor: plan thumbnails for {slug}")
    set_step(v, "thumb_plan", dispatch("studio_step.yml"))


def start_thumb_make(st, slug, cartoon=None):
    v = st["videos"][slug]
    if cartoon is None:  # (a retry must keep the cartoon path: the Kaggle-thumb path can't read the film's tags)
        cartoon = is_cartoon(slug)
    write_file("episodes/THUMB", f"{slug}\n{v['thumb_kaggle_tag']}\n{'cartoon' if cartoon else ''}\n# {NOW}\n")
    commit_push(f"Conductor: build thumbnails for {slug}")
    set_step(v, "thumb_make", dispatch("thumb_make.yml"))


def is_cartoon(slug):
    p = os.path.join(ROOT, "episodes", slug, "storyboard.json")
    return os.path.exists(p) and json.load(open(p, encoding="utf-8")).get("style") == "cartoon"


def needs_casting(slug):
    from studio import storyboard as SBm
    sb = json.load(open(os.path.join(ROOT, "episodes", slug, "storyboard.json")))
    return [c for c, x in sb["chars"].items() if SBm.needs_cast(sb, x)]


# ---------------------------------------------------------------- what happens when a step finishes
def retry(st, slug):
    v = st["videos"][slug]
    step = v.get("retry_step")
    if step not in RETRYABLE:  # (lost or odd: take the last real step from the history)
        past = [h.split()[-1] for h in v.get("history", []) if h.split()[-1] in RETRYABLE]
        step = past[-1] if past else "research"
    starts = {"research": lambda: start_research(st, slug), "research_again": lambda: start_research(st, slug, deepen="again"), "write": lambda: start_write(st, slug, v.get("notes", "")),
     "draft": lambda: start_kaggle(st, slug, "write"),
     "judge": lambda: (step_cmd("screenwriter.py", slug, "--judge-only"),
                       commit_push(f"Conductor: judge {slug}"), set_step(v, "judge", dispatch("studio_step.yml"))),
     "pick": lambda: start_pick(st, slug, v["kaggle_tag"]), "cut": lambda: start_cut(st, slug),
     "cast": lambda: start_kaggle(st, slug, "cast"), "paint": lambda: start_kaggle(st, slug, *(v.get("kaggle_args") or ["film", "", ""]),
                                   fetch=v.pop("fetch_kernel", False)),
     "thumb_plan": lambda: start_thumb_plan(st, slug), "thumb_paint": lambda: start_kaggle(st, slug, "thumb"),
     "thumb_make": lambda: start_thumb_make(st, slug), "inspect": lambda: start_inspect(st, slug),
     "remake": lambda: start_remake(st, slug, (v.get("remake") or {}).get("parts", ["thumb"]),
                                    (v.get("remake") or {}).get("note", ""), quiet=True),
     "upload": lambda: (write_file("episodes/UPLOAD", f"{slug}\n{v['film_tag']}\n{v.get('thumbs_tag', '')}\n# {NOW}\n"),
                        commit_push(f"Conductor: upload {slug}"),
                        set_step(v, "upload", dispatch("film_upload.yml"))),
     "short_upload": lambda: start_short_upload(st, slug),
     **{s: (lambda s=s: start_doc(st, slug, s)) for s in DOC_STEPS}}
    starts[step]()  # if this raises, retry_step stays: the next round tries again (and counts the error)
    v.pop("retry_step", None)
    v.pop("retry_at", None)


RETRYABLE = ("research", "research_again", "write", "draft", "judge", "pick", "cut", "cast", "paint", "thumb_plan", "thumb_paint",
             "thumb_make", "inspect", "remake", "upload", "short_upload", "doc_write", "doc_prepare", "doc_paint", "doc_cut", "doc_watch", "doc_draft")
DOC_STEPS = ("doc_write", "doc_prepare", "doc_paint", "doc_cut", "doc_watch", "doc_draft")


def mark_rewrites(d, problems):
    """Tell the screenwriter which chapters to rewrite for the checker's problems: chapters named by line id (A12 =
    chapter 1), else the weakest chapter."""
    p = os.path.join(d, "writer_progress.json")
    if not os.path.exists(p):
        return
    prog = json.load(open(p))
    chs = prog.get("chapters", {})
    todo = {}
    for pr in problems:
        for letter in set(re.findall(r"\b([A-I])\d{2}\b", pr)):
            k = str(ord(letter) - ord("A"))
            if k in chs:
                todo[k] = (todo.get(k, "") + " " + pr)[:600]
    if not todo and chs:
        k = min(chs, key=lambda x: chs[x].get("score", 0))
        todo[k] = "; ".join(problems)[:600]
    prog["rewrite"] = {**prog.get("rewrite", {}), **todo}
    json.dump(prog, open(p, "w"), indent=1, ensure_ascii=False)


def call_doctor(run_id, slug="", step=""):
    """Start the studio doctor on a failed run (docs/DOCTOR_RULES.md)."""
    try:
        write_file("ops/DOCTOR", f"{run_id}\n{slug}\n{step}\n# {NOW}\n")
        commit_push(f"Conductor: doctor for {slug or 'a job'} ({step or run_id})")
        dispatch("doctor.yml")
    except Exception as e:
        print(f"[conductor] doctor: {type(e).__name__} {e}", flush=True)


WATCHED = ("tests.yml", "builder.yml", "abtest.yml", "health.yml", "strategist.yml", "trends.yml", "analytics.yml", "policy_watch.yml", "shorts_upload.yml", "site.yml",
           "shorts_peak.yml", "conductor_duty.yml")


def help_needed(st):
    """When the doctor couldn't fix the same problem on two different days, the owner gets ONE plain message with a
    ready-made request he can hand to anyone (a developer, or any AI assistant that can work on GitHub), and
    data/HELP_NEEDED.md holds everything a fixer needs (owner, 18 Dec 2026: someone must be able to fix it)."""
    p = os.path.join(ROOT, "data", "doctor_log.json")
    if not os.path.exists(p):
        return
    told = set(st.get("helped", []))
    new = [v for v in json.load(open(p)).get("visits", []) if v.get("needs_human") and v.get("sig") not in told]
    if not new:
        return
    v = new[-1]
    run_url = f"https://github.com/{REPO}/actions/runs/{v.get('run')}"
    text = (f"# Help needed ({v['at'][:10]})\n\nThe studio's doctor could not fix this by itself on two different "
            f"days.\n\n- What went wrong: {v.get('diagnosis', '?')}\n- Where: {v.get('slug') or '-'} / "
            f"{v.get('step') or '-'}\n- The failing run (log): {run_url}\n- Its last try was rejected because: "
            f"{v.get('rejected', '-')}\n\n## To whoever fixes it\nRead docs/SYSTEM_MAP.md, docs/TROUBLESHOOTING.md and "
            "docs/DOCTOR_RULES.md. Fix the cause, run `python -m pytest -q` (all must pass), commit to main. The "
            "conductor picks the fix up by itself (it restarts on new code) and retries the step.\n")
    open(os.path.join(ROOT, "data", "HELP_NEEDED.md"), "w").write(text)
    commit_push("Conductor: help needed (see data/HELP_NEEDED.md)")
    st["helped"] = list(told | {v.get("sig")})[-50:]
    notify.telegram(
        f"🆘 The studio has a problem it couldn't fix by itself for two days:\n{v.get('diagnosis', '')[:300]}\n\n"
        "It keeps retrying, so nothing is lost. To get it fixed, send this to a developer, or paste it into an AI "
        "assistant that can edit GitHub (e.g. Claude Code):\n\n"
        f"\"Please fix the problem described in https://github.com/{REPO}/blob/main/data/HELP_NEEDED.md "
        f"in the GitHub repo {REPO}, following its docs, and make sure all tests pass.\"",
        button=("Open the details", f"https://github.com/{REPO}/blob/main/data/HELP_NEEDED.md"))


def watch_jobs(st):
    """Once a day: scheduled jobs that failed since yesterday get the doctor (one visit per run)."""
    if st.get("watch_day") == NOW[:10]:
        return
    st["watch_day"] = NOW[:10]
    seen = set(st.get("doctored", []))
    for wf in WATCHED:
        try:
            runs = json.loads(gh("run", "list", "--repo", REPO, "--workflow", wf, "--limit", "3", "--json",
                                 "databaseId,conclusion,createdAt"))
        except Exception:
            continue
        for r in runs[:1]:  # only the latest run of each job matters
            if r.get("conclusion") == "failure" and r["databaseId"] not in seen:
                seen.add(r["databaseId"])
                call_doctor(r["databaseId"], "", wf.split(".")[0])
                break
    st["doctored"] = sorted(seen)[-50:]


def count_failure(v, slug):
    """A step failed: retry soon, then daily; after 3 days drop the video (nobody is there to fix it)."""
    if v.get("step") == "doc_watch" and v.get("fails", 0) >= 1:  # (tried twice)
        send_review(v, slug, "• The studio couldn't watch this film shot by shot (the free GPU was busy or used up), so please look a little more carefully.")
        return
    if v.get("step") == "doc_paint" and v.get("look") == "story" and v.get("fails", 0) >= 1:
        # (tried twice) the story engine draws its films itself; the few painted moments are welcome, not needed
        print(f"[conductor] {slug}: no painted scenes this time, the film is made without them", flush=True)
        v["fails"] = 0
        start_doc({"videos": {slug: v}}, slug, "doc_cut")
        return
    if v.get("step") == "inspect":  # the final check is a bonus: never hold the film back because it couldn't run
        send_review(v, slug, "• The automatic final check couldn't run this time (the free GPU was busy or "
                             "used up), so please look a little more carefully.")
        return
    v["fails"] = v.get("fails", 0) + 1
    if v["fails"] <= 3:  # usually a hiccup or the free AI's daily limit: wait, then try again
        wait = [0, 30, 90, 240][v["fails"]]
        v["retry_at"] = (datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
                         + datetime.timedelta(minutes=wait)).isoformat() + "Z"
        v["retry_step"] = v["step"]
        print(f"[conductor] {slug}: {v['step']} failed, retry {v['fails']} in {wait} min", flush=True)
        if v["fails"] == 2 and v.get("run"):  # failed twice: the doctor looks at it before the next try
            call_doctor(v["run"], slug, v["step"])
        if v["fails"] == 2:
            say(f"⏳ {v.get('title', slug)}: the {v['step']} step failed again (often the free AI's daily "
                f"limit). Trying again in {wait} minutes.")
        set_step(v, "waiting_retry")
    else:
        # no developer is watching: wait a day and try again (outages and upstream changes often clear by
        # themselves); after 3 such days, give up on this video so the channel keeps moving
        v["stuck_days"] = v.get("stuck_days", 0) + 1
        if v["stuck_days"] > 3 and v["step"] not in POSTING and v.get("film_tag") and \
                (v.get("thumbs_tag") or v.get("prev_thumbs_tag")) and \
                any(h.endswith(" film_review") for h in v.get("history", [])):
            # redoing a part of a film the owner already had (Make it again, /change) kept failing: the film comes
            # back as it was, never dropped
            parts = (v.pop("remake", None) or {}).get("parts", [])
            v["thumbs_tag"] = v.get("thumbs_tag") or v.pop("prev_thumbs_tag", None)
            v.pop("stuck_days", None)
            v["fails"] = 0
            say(f"⚠️ {v.get('title', slug)}: redoing {', '.join(parts) or 'the changes'} kept failing for 3 days, so "
                f"the film is back as it was. Approve it, or try Make it again later: {SITE}")
            set_step(v, "film_review", waiting="your OK on the film")
            return
        if v["stuck_days"] > 3 and v["step"] not in POSTING:  # (an approved film is never dropped: keep trying)
            say(f"❌ {v.get('title', slug)}: the {v['step']} step kept failing for 3 days, so this video is "
                f"dropped and the studio moves on to the next story. (Details for a developer: "
                f"https://github.com/{REPO}/actions/runs/{v['run']})")
            v["note"] = f"{v['step']} failed for 3 days"
            set_step(v, "stopped")
            return
        v["fails"] = 0
        v["retry_step"] = v["step"]
        v["retry_at"] = (datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
                         + datetime.timedelta(hours=24)).isoformat() + "Z"
        if v["stuck_days"] == 1:
            say(f"⚠️ {v.get('title', slug)}: the {v['step']} step failed 4 times today. I'll try again "
                "tomorrow; nothing for you to do.")
        set_step(v, "waiting_retry")


def advance(st, slug):
    v = st["videos"][slug]
    if v["step"] == "waiting_retry":
        if NOW >= v.get("retry_at", NOW):
            other = ai_step_running(st, slug)
            if v.get("retry_step") in AI_STEPS and other:
                return  # one AI-heavy step at a time, so two jobs don't drain the same free allowance
            if v.get("kind") == "doc_short" and film_needs_pen(st):
                return  # (the best writers have 20 questions a day: the film gets them)
            retry(st, slug)
        return
    if v["step"] == "short_wait":  # the film is on YouTube; its Short follows on its own
        if NOW >= v.get("short_at", NOW):
            start_short_upload(st, slug)
        return
    if not v.get("run") or v["step"] in ("script_review", "cast_review", "film_review", "clip_review", "done",
                                         "stopped"):
        return
    status, concl = run_status(v["run"])
    if status != "completed":
        started = datetime.datetime.fromisoformat(v["since"].rstrip("Z"))
        hours = (datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) - started).total_seconds() / 3600
        if hours > STEP_TIMEOUT_H.get(v["step"], 6) + 1:  # a run stuck past its job's own limit: stop it; the
            if not str(v["run"]).startswith("pending:"):  # failure is then retried as usual
                gh("run", "cancel", str(v["run"]), "--repo", REPO, check=False)
                print(f"[conductor] {slug}: {v['step']} stuck for {hours:.1f} h, cancelled", flush=True)
                return
            status, concl = "completed", "failure"  # (a run that never appeared at all: a failed start)
        else:
            return
    subprocess.run(["git", "pull", "-q"], cwd=ROOT)
    if v["step"] == "clip":  # the after-release best-moment check (never retried in a loop: it's optional)
        tag = latest_release(f"clip-{slug}", v["since"]) if concl == "success" else None
        if tag:
            v["clip_tag"] = tag
            say(f"📱 Viewers of {v.get('title', slug)} watched one moment more than the rest, and it works as a "
                f"Short on its own.\n👉 Watch it and approve it here (ready in a few minutes): {SITE}")
            set_step(v, "clip_review", waiting="your OK on the extra Short")
        else:
            v["peak"] = "none" if concl == "success" else "failed"
            set_step(v, "done")
        return
    if concl != "success":
        ex_p = os.path.join(ROOT, "data", "ai_exhausted.json")
        ex = json.load(open(ex_p)) if os.path.exists(ex_p) else {}
        if v["step"] == "doc_draft":  # (no graphics card today, or it broke off: nothing is lost, the online writer goes on when its allowance is back)
            v["retry_at"], v["retry_step"] = next_free(ex.get("tried") or []).isoformat() + "Z", "doc_write"
            set_step(v, "waiting_retry")
            return
        quota = v["step"] in AI_STEPS + ("draft", "cast", "thumb_make", "remake", "doc_prepare", "doc_cut") and \
            ex.get("at", "") >= v.get("since", "9")  # (a remake needs the free AI too: its quota is a wait)
        kq_p = os.path.join(ROOT, "data", "kaggle_quota.json")
        kq = json.load(open(kq_p)) if os.path.exists(kq_p) else {}
        if v["step"] in ("draft", "cast", "paint", "thumb_paint", "doc_paint", "doc_watch") and kq.get("at", "") >= v.get("since", "9"):
            # Kaggle's weekly free GPU hours are used up: wait for them (not a failure), checking once a day
            v["gpu_waits"] = v.get("gpu_waits", 0) + 1
            if v["gpu_waits"] <= 8:
                v["retry_step"], v["retry_at"] = v["step"], (datetime.datetime.now(datetime.timezone.utc).replace(
                    tzinfo=None) + datetime.timedelta(hours=24)).isoformat() + "Z"
                if v["gpu_waits"] == 1:
                    say(f"⚠️ {v.get('title', slug)}: Kaggle's free GPU hours for this week are used up. It "
                        "continues by itself when they refill (Kaggle resets them weekly).")
                set_step(v, "waiting_retry")
                return
        if quota and v["step"] == "doc_write" and not v.get("doc_redo") and own_pen_free(v, slug):
            # the free AIs are used up for today: the script goes on at once with the studio's own AI, which has no daily limit
            v["own_pen"] = v.get("own_pen", 0) + 1
            start_doc(st, slug, "doc_draft")
            return
        if quota:
            v["quota_waits"] = v.get("quota_waits", 0) + 1
        if quota and v["quota_waits"] <= 6:  # (more than 6 waits in a row: something else is wrong - count it)
            # the free AIs' daily allowance ran out: not a failure. Saved progress is kept; continue after the reset
            # (next_free knows when that is). Retried without counting as a failure.
            nxt = next_free(ex.get("tried") or [])
            v["retry_at"] = nxt.isoformat() + "Z"
            v["retry_step"] = v["step"]
            if not v.get("quota_told"):
                say(f"⏳ {v.get('title', slug)}: today's free AI allowance is used up during {v['step']}. The work "
                    f"so far is saved; I'll continue at {nxt:%H:%M} UTC. (/retry to try sooner.)")
                v["quota_told"] = True
            set_step(v, "waiting_retry")
            return
        count_failure(v, slug)
        return
    v["_succeeded"] = True  # the counters are reset in main() only once its output was handled without a crash
    d = os.path.join(ROOT, "episodes", slug)
    if v["step"] in DOC_STEPS:
        doc_done(st, slug)
    elif v["step"] == "research":
        from studio import research
        r = json.load(open(os.path.join(d, "research.json")))
        if r.get("version") == 2:  # coverage check: can this research carry an exact "how they did it" film?
            gaps = r.get("gaps", [])
            if v.get("kind") == "doc_short":  # (one thing told to its end needs far less than a whole life in business)
                if research.short_ok(r):
                    start_write(st, slug)
                else:
                    v["note"] = "sources too weak even for a Short"
                    set_step(v, "stopped")
                return
            if gaps and not v.get("deepened"):
                v["deepened"] = True
                start_research(st, slug, deepen=True)
                return
            if gaps and not research_ok(r) and not v.get("dug_again") and research.short_ok(r) and google_was_out(v):
                # a good story that was researched while Google's free AI was used up: it gets one more round with it, before it is given up
                v["dug_again"], v["retry_step"] = True, "research_again"
                v["retry_at"] = next_free(["voice"]).isoformat() + "Z"
                set_step(v, "waiting_retry")
                return
            if gaps and not research_ok(r) and own_shorts_on() and research.short_ok(r):  # (nothing good is thrown away)
                v["kind"] = "doc_short"
                v["note"] = ("not enough for a film, made as a Short: " + "; ".join(gaps))[:200]
                say(f"ℹ️ {v['name']}'s story doesn't carry a whole film, but there is a good Short in it. Making that, and looking for the next film.")
                start_write(st, slug)
                next_story(st)
                return
            if gaps and not research_ok(r):
                say(f"ℹ️ {v['name']}'s story isn't documented well enough for a detailed film ({'; '.join(gaps)}). "
                    "Skipping it; the studio will pick another story.")
                v["note"] = ("sources too weak: " + "; ".join(gaps))[:200]
                set_step(v, "stopped")
                next_story(st)
                return
            if not v.get("listened") and not any("podcasts.apple.com" in u and "i=" in u for u in r.get("pages") or {}):
                v["listened"] = True  # before a film is written, whoever talked about it for an hour somewhere has been heard (minutes, when there is nobody)
                start_research(st, slug, deepen="hear")
                return
            start_write(st, slug)
            return
        strong = sum(1 for c in r["claims"] if c.get("strong"))
        if strong < (6 if v.get("kind") == "tool_short" else 35):
            say(f"⚠️ Only {strong} well-sourced facts found for {v['name']}. That's too thin for a detailed 8-10 minute story. "
                "Send /topics for other ideas, or /make another person.")
            v["note"] = f"sources too weak: only {strong} well-sourced facts"
            set_step(v, "stopped")
            return
        start_write(st, slug)
    elif v["step"] == "draft":
        import zipfile
        tag = latest_release(f"kaggle-write-{slug}", v.get("since"))
        tmp = "/tmp/draft_dl"
        gh("release", "download", tag, "--repo", REPO, "-p", "outputs.zip", "-D", tmp, "--clobber")
        z = zipfile.ZipFile(os.path.join(tmp, "outputs.zip"))
        names = set(z.namelist())
        got = []
        for f in ("storyboard.json", "writer_progress.json", "writer_log.json", "research.json"):
            src = next((n for n in (f"out/{f}", f) if n in names), None)
            if src:
                open(os.path.join(d, f), "wb").write(z.read(src))
                got.append(f)
        if "storyboard.json" not in got:
            # the draft stopped part-way (e.g. at the shot layout) or returned nothing: keep any progress and let
            # Kaggle continue it, twice; then it counts as a failed step (retried daily, dropped after 3 days)
            v["draft_tries"] = v.get("draft_tries", 0) + 1
            if "writer_progress.json" in got:
                commit_push(f"Conductor: partial draft for {slug} from {tag}")
            if v["draft_tries"] <= 2:
                start_kaggle(st, slug, "write")
            else:
                v.pop("draft_tries")
                count_failure(v, slug)
            return
        v.pop("draft_tries", None)
        commit_push(f"Conductor: draft for {slug} from {tag}")
        step_cmd("screenwriter.py", slug, "--judge-only")
        commit_push(f"Conductor: judge {slug}")
        set_step(v, "judge", dispatch("studio_step.yml"))
    elif v["step"] in ("write", "judge"):
        from studio import storyboard as SB, writer
        sb = json.load(open(os.path.join(d, "storyboard.json")))
        lg = os.path.join(d, "writer_log.json")
        if sb.get("kind") == "long" and os.path.exists(lg):  # screenwriter v2: its own checks + the judge decide
            problems = SB.check(sb, draft=True) + json.load(open(lg)).get("problems", [])
        else:
            problems = SB.check(sb, draft=True) + writer.fact_gate(sb, json.load(open(os.path.join(d, "research.json"))))
        v["title"] = sb.get("title", slug)
        script = writer.script_text(sb)
        write_file(f"episodes/{slug}/script.md", script)
        commit_push(f"Conductor: script for {slug}")
        if v.get("kind") == "tool_short":
            say(f"📝 Script ready: {v['title']}\n\n{script}")
            mp = os.path.join(d, "media", "media.json")
            if os.path.exists(mp):
                m = json.load(open(mp))
                off = [i for i in m["items"] if i.get("kind") != "illustration"]
                ill = [i for i in m["items"] if i.get("kind") == "illustration"]
                if off:
                    say("🖼 Official material from the maker's press kit will be shown ("
                        + ", ".join(i["file"] for i in off) + "). Their terms say:\n\"" +
                        off[0].get("terms_quote", "") + f"\"\n{off[0].get('page', '')}")
                elif ill:
                    say(f"🖼 No official app material whose terms allow media use was found, so the Short shows "
                        f"{len(ill)} of our own illustrated screens of how it's used (our design, no logo, tagged "
                        "\"Illustration\").")
                else:
                    say("🖼 No official app material whose terms allow media use was found, so the Short uses "
                        "only our own animation.")
        elif owner_reviews_all():
            n = len(sb["lines"])
            chapters = [b["chapter"][1] for b in sb["beats"] if b.get("chapter")]
            say(f"📝 Script ready: {v['title']}\n{n} lines, about {round(n * 4.6 / 60)} minutes, "
                f"{len(chapters)} chapters:\n" + "\n".join(f"{i}. {c}" for i, c in enumerate(chapters, 1)) +
                f"\n\nRead the whole script: https://github.com/{REPO}/blob/main/episodes/{slug}/script.md")
        if not owner_reviews_all() and v.get("kind") != "tool_short":
            if problems and v.get("auto_rewrites", 0) < 3:  # the studio's own checks decide: rewrite, don't ask
                v["auto_rewrites"] = v.get("auto_rewrites", 0) + 1
                print(f"[conductor] {slug}: script has {len(problems)} problems, rewrite {v['auto_rewrites']}", flush=True)
                if os.path.exists(os.path.join(d, "writer_log.json")) and sb.get("kind") == "long":
                    mark_rewrites(d, problems)  # screenwriter v2 keeps its progress: name the chapters to redo,
                    start_write(st, slug, v.get("notes", ""))  # or the same script would just come back
                else:
                    start_write(st, slug, "Fix these problems: " + "; ".join(problems[:15]))
                return
            if problems:
                say(f"⚠️ {v.get('title', slug)}: after 3 rewrites the script still doesn't meet the quality bar, so "
                    "I've stopped it rather than make a weak film. I'll pick the next story.")
                v["note"] = "script quality bar not met after 3 rewrites"
                set_step(v, "stopped")
                return
            after_script(st, slug)
            return
        if problems:
            say("Problems the checker still sees:\n" + "\n".join(f"- {p}" for p in problems[:15]))
        say(f"👉 Read and approve it here: {SITE}\n(or reply /approve, or /change <what to change>)")
        set_step(v, "script_review", waiting="your OK on the script")
    elif v["step"] == "cast":
        tag = latest_release(f"kaggle-cast-{slug}", v.get("since"))
        v["cast_tag"] = tag
        url = f"https://github.com/{REPO}/releases/tag/{tag}"
        chars = needs_casting(slug)
        if not owner_reviews_all():  # the studio picks faces and voices itself
            auto_cast(st, slug)
            start_kaggle(st, slug, "film")
            return
        if is_cartoon(slug):  # drawn characters: only a voice to pick
            say(f"🎭 Casting ready for {', '.join(chars)}: 3 voices each.\n"
                f"👉 Listen and pick here (ready in a few minutes): {SITE}\n"
                f"(or download outputs.zip: {url} and reply e.g. /cast {chars[0]} 2 = voice 2)")
            set_step(v, "cast_review", waiting="voice picks")
            return
        say(f"🎭 Casting ready for {', '.join(chars)}: 6 faces and 3 voices each.\n"
            f"👉 See, listen and pick here (ready in a few minutes): {SITE}\n"
            f"(or download outputs.zip: {url} and reply e.g. /cast {chars[0]} 2 1 = face 2, voice 1)")
        set_step(v, "cast_review", waiting="face and voice picks")
    elif v["step"] == "paint":
        tag = latest_release(f"kaggle-film-{slug}", v.get("since"))
        if not tag:  # the run passed but published nothing: a failed try, never a pick of nothing
            v.pop("_succeeded", None)
            count_failure(v, slug)
            return
        v.setdefault("kaggle_tags", [])
        if tag not in v["kaggle_tags"]:
            v["kaggle_tags"].append(tag)
        start_pick(st, slug, tag)
    elif v["step"] == "pick":
        rep = open(os.path.join(d, "pick_report.md")).read()
        redo = re.search(r"Redo: (.*)", rep)
        redo = [] if not redo or redo.group(1).strip() == "none" else [x.strip() for x in redo.group(1).split(",")]
        known_shots = set(json.load(open(os.path.join(d, "storyboard.json"))).get("shots") or {})
        redo = [x for x in redo if x in known_shots or not known_shots]  # (never repaint an unused picture)
        full_run = (v.get("kaggle_args") or ["film", "", ""])[1:] == ["", ""]
        if full_run:  # a full paint job that came back with holes: those are made again, never skipped
            for key, add in (("Missing shots", "redo"), ("Missing voices", "voices")):
                m = re.search(rf"{key}: (.*)", rep)
                got = [] if not m or m.group(1).strip() == "none" else [x.strip() for x in m.group(1).split(",")]
                if add == "redo":
                    got = [x for x in got if x in known_shots or not known_shots]
                if got and add == "redo":
                    v["pending_shots"] = sorted(set(v.get("pending_shots", [])) | set(got))
                if got and add == "voices" and not v.get("redo_lines"):
                    v["redo_lines"] = ",".join(got[:200])
            if "Music: missing" in rep:  # the film's own music failed: made on its own before the cut
                v["need_music"] = True
        else:  # a partial job (e.g. the Short's new lines after "Make it again"): the lines it was asked for and
            asked = set(str((v.get("kaggle_args") or ["", "", ""])[1]).split(",")) - {"", "none", "music"}
            m = re.search(r"Missing voices: (.*)", rep)  # didn't make are recorded once more - else the cut would
            got = {x.strip() for x in m.group(1).split(",")} if m else set()  # use the OLD recording of that line
            miss = sorted(asked & got)
            if miss and not v.get("redo_missing") and not v.get("redo_lines"):
                v["redo_missing"] = True
                v["redo_lines"] = ",".join(miss)
        revoice = re.search(r"Revoice: (.*)", rep)
        revoice = [] if not revoice or revoice.group(1).strip() == "none" else \
            [x.strip() for x in revoice.group(1).split(",")][:25]
        if revoice and not v.get("revoiced") and not v.get("redo_lines"):
            v["revoiced"] = True  # once: a line that stays unclear after that goes in as is
            v["redo_lines"] = ",".join(revoice)
        if v.get("pending_shots") and not redo:  # shots the first pick rejected, kept across a voice-only redo
            redo = v.pop("pending_shots")
        if v.get("redo_lines"):  # voices to redo (e.g. a line changed after the film job started)
            lines = v.pop("redo_lines")
            if redo:
                v["pending_shots"] = redo
            say(f"🎙️ Re-recording {len(lines.split(','))} line(s): {lines}")
            start_kaggle(st, slug, "film", lines=lines, shots="none")
            return
        if redo and not v.get("redone"):
            v["redone"] = True
            say(f"🎨 Repainting {len(redo)} shot(s) that failed the quality check: {', '.join(redo)}")
            start_kaggle(st, slug, "film", lines="none", shots=",".join(redo))
            return
        if v.pop("need_music", False) and not v.get("music_tried"):
            v["music_tried"] = True  # (once: if it fails again, the cutter's own simple score is used)
            start_kaggle(st, slug, "film", lines="music", shots="none")
            return
        start_cut(st, slug)
    elif v["step"] in ("upload", "short_upload"):
        up = json.load(open(os.path.join(d, "upload.json")))
        try:  # extra Shorts cut from the film: only older (non-cartoon) films that planned any (a drawn film's
            from studio import shorts_queue  # one Short has its own script and went up with the film)
            q = shorts_queue.load()
            before = {i["id"] for i in q["items"]}
            added = [i for i in shorts_queue.enqueue_film(slug, v["film_tag"])["items"] if i["id"] not in before]
            if added:
                say(f"📱 {len(added)} extra Short(s) from {v.get('title', slug)} are in the Shorts calendar.")
        except Exception as e:
            print(f"[conductor] shorts queue: {e}", flush=True)
        def when(iso):  # "Sat 26 Dec, 7:30 pm" in India time
            if not iso:
                return "now"
            t = datetime.datetime.fromisoformat(iso.replace("Z", "")) + datetime.timedelta(hours=5, minutes=30)
            return t.strftime("%a %d %b, %I:%M %p").replace(" 0", " ")
        if up.get("short_id"):
            say(f"📺 On YouTube:\nFilm: https://youtu.be/{up['film_id']}\nIts Short: https://youtu.be/{up['short_id']} "
                f"(public {when(up.get('short_publish_at'))})\n"
                "(marked as altered/synthetic content, as YouTube asks for AI voices and dramatised scenes)")
            set_step(v, "done")
        elif up.get("short_upload_after"):
            v["short_at"] = up["short_upload_after"]
            if v["step"] == "upload":
                say(f"📺 The film is on YouTube (goes public {when(up.get('film_publish_at'))}):\n"
                    f"https://youtu.be/{up['film_id']}\nIts Short is uploaded on its own in about an hour and goes "
                    f"public {when(up.get('short_publish_at'))}.")
            set_step(v, "short_wait")
        else:
            say(f"📺 On YouTube (goes public {when(up.get('film_publish_at'))}):\nhttps://youtu.be/{up['film_id']}")
            set_step(v, "done")
    elif v["step"] == "cut":
        v["film_tag"] = latest_release(f"film-{slug}", v.get("since"))
        if not v["film_tag"]:
            v.pop("_succeeded", None)
            count_failure(v, slug)
            return
        if v.get("kind") == "tool_short":  # the Short is the deliverable (YouTube picks Shorts covers from frames)
            say(f"📱 Short ready: {v.get('title', slug)}\n"
                f"👉 Watch and approve it here (ready in a few minutes): {SITE}\n"
                "(or reply /approve to put it in the Shorts calendar, or /change <what to change>)")
            set_step(v, "film_review", waiting="your OK on the Short")
            return
        qa_p = os.path.join(d, "film_qa.json")
        qa = json.load(open(qa_p)) if os.path.exists(qa_p) else {}
        if qa.get("made", "") < v.get("since", "9"):
            qa = {}  # (from an earlier cut: never act on another film's check)
        if qa.get("repaint") and not v.get("qa_repainted"):  # the film check saw serious picture problems:
            v["qa_repainted"] = True                         # repaint those shots once, then cut again
            print(f"[conductor] {slug}: film check asks to repaint {qa['repaint']}", flush=True)
            start_kaggle(st, slug, "film", lines="none", shots=",".join(qa["repaint"]))
            return
        if not v.get("thumbs_tag"):
            start_thumb_plan(st, slug)  # thumbnails are painted fresh for every video, after the film is cut
            return
        again = v.pop("recut_after", None)
        if again:  # a drawing fix arrived while this cut was running: draw it again before the owner sees it
            if isinstance(again, str):
                say(again)
            start_cut(st, slug)
            return
        say(f"🎬 {v.get('title', slug)} was cut again with your changes:\n"
            f"👉 Watch and approve it here (ready in a few minutes): {SITE}\n"
            "(or reply /approve, or /change <what to change>)")
        set_step(v, "film_review", waiting="your OK on the film")
    elif v["step"] == "remake":
        if not os.path.exists(os.path.join(d, "remake.json")):
            raise RuntimeError("the remake step left no remake.json")
        remake_next(st, slug)
    elif v["step"] == "thumb_plan":
        sbj = json.load(open(os.path.join(d, "storyboard.json")))
        if sbj.get("style") == "cartoon":  # drawn from the film's own sets and characters: no Kaggle painting
            v["thumb_kaggle_tag"] = " ".join(v.get("kaggle_tags") or [v.get("kaggle_tag", "")])
            start_thumb_make(st, slug, cartoon=True)
            return
        start_kaggle(st, slug, "thumb")
    elif v["step"] == "thumb_paint":
        v["thumb_kaggle_tag"] = latest_release(f"kaggle-thumb-{slug}", v.get("since"))
        start_thumb_make(st, slug)
    elif v["step"] == "thumb_make":
        v["thumbs_tag"] = latest_release(f"thumbs-{slug}")
        json.load(open(os.path.join(d, "thumb_choice.json")))  # (no choice file = the step really failed: retried)
        if v.get("kind") != "tool_short" and v.get("inspect_round", 0) < 2:  # look before the owner does
            start_inspect(st, slug)
            return
        send_review(v, slug, v.pop("inspect_note", ""))
    elif v["step"] == "inspect":
        import zipfile
        from studio import inspector
        tag = latest_release(f"kaggle-inspect-{slug}", v.get("since"))
        insp = {}
        if tag:
            tmp = "/tmp/inspect_dl"
            gh("release", "download", tag, "--repo", REPO, "-p", "outputs.zip", "-D", tmp, "--clobber")
            z = zipfile.ZipFile(os.path.join(tmp, "outputs.zip"))
            if "out/inspection.json" in z.namelist():
                insp = json.loads(z.read("out/inspection.json"))
                open(os.path.join(d, "inspection.json"), "w").write(json.dumps(insp, indent=1, ensure_ascii=False))
                commit_push(f"Conductor: final check of {slug}")
        if not insp:
            count_failure(v, slug)  # (-> straight to the owner, with a note)
            return
        act = insp.get("actions") or {}
        first = v.get("inspect_round", 1) < 2
        if first and (act.get("repaint") or act.get("recut")):
            v.pop("thumbs_tag", None)  # (after the new cut: new thumbnails from the new sets, then the check again)
        if first and act.get("repaint"):  # a painted set has a person, gibberish or a logo: repaint, then all again
            v["qa_repainted"] = True
            say(f"🔧 {v.get('title', slug)}: the final check found a problem in "
                f"{len(act['repaint'])} background picture(s); repainting them and redoing the film (about 2 hours).")
            start_kaggle(st, slug, "film", lines="none", shots=",".join(act["repaint"]))
            return
        if first and act.get("recut"):
            start_cut(st, slug)
            return
        if first and act.get("rethumb"):
            start_thumb_plan(st, slug)
            return
        send_review(v, slug, inspector.summary(insp))


# ---------------------------------------------------------------- owner commands
def start_video(st, item):
    """Create a video from a queue item {kind: long|tool_short, name, product, slug?} and start its research."""
    kind = item.get("kind", "long")
    if kind == "tool_short":
        slug = item.get("slug") or "short-" + slugify(item["name"])
        st["videos"][slug] = {"name": item["name"], "product": item["name"], "kind": "tool_short",
                              "title": f"Short: {item['name']}", "history": []}
        say(f"👍 Making an honest Short about {item['name']}: research, then the script for your OK.")
    else:
        slug = item.get("slug") or slugify(item["product"]) or slugify(item["name"])
        if kind == "doc_short" and slug in st["videos"]:
            slug = f"{slug}-short"
        st["videos"][slug] = {"name": item["name"], "product": item["product"], "kind": kind,
                              "title": f"{item['name']} ({item['product']})", "history": [],
                              **({"topic_urls": item["urls"][:8]} if item.get("urls") else {}), **({k: item[k] for k in ("wanted", "hook") if item.get(k) is not None})}
        say(f"👍 Starting a {'Short of its own' if kind == 'doc_short' else 'video'} about {item['name']} ({item['product']}): research (1-2 hours), then the script.")
    st["current"] = slug
    start_research(st, slug)
    return slug


def queue_or_start(st, item):
    b = busy(st)
    if b:
        st.setdefault("queue", []).append(item)
        say(f"🗂 Added to the queue as #{len(st['queue'])}: {item['name']}. The studio is busy with "
            f"{st['videos'][b].get('title', b)} and starts this one as soon as it reaches your review.")
        return None
    return start_video(st, item)


AI_STEPS = ("research", "write", "judge", "thumb_plan", "doc_write")


def film_needs_pen(st):
    """Is a film's script being written, or waiting for the writers' allowance? Or is it being recorded and cut (its shot plan takes about four
    of the same questions), or about to be within two hours?"""
    soon = (datetime.datetime.strptime(NOW[:19], "%Y-%m-%dT%H:%M:%S") + datetime.timedelta(hours=2)).isoformat() + "Z"
    for x in st["videos"].values():
        step = x.get("retry_step") if x.get("step") == "waiting_retry" else x.get("step")
        if x.get("kind") != "doc_short" and (step == "doc_write" or (step in ("doc_prepare", "doc_paint", "doc_cut") and (x["step"] != "waiting_retry" or str(x.get("retry_at") or "") <= soon))):
            return True
    return False


def ai_step_running(st, me):
    """Another video currently running an AI-heavy step (research, script writing, thumbnail planning)?"""
    return next((s_ for s_, x in st["videos"].items() if s_ != me and x.get("step") in AI_STEPS), None)


def revive(v):
    """Run a waiting or failed step again now (fresh failure count)."""
    if str(v.get("step", "")).endswith("_failed"):
        v["retry_step"] = v["step"][:-len("_failed")]
        v["step"], v["waiting"] = "waiting_retry", None
    if v.get("step") == "waiting_retry":
        v["retry_at"] = NOW
        v["fails"] = 0


POSTING = ("upload", "short_wait", "short_upload")  # approved and on its way to YouTube: nothing is being made


def busy(st):
    """The video the studio is actively making (not one that only waits for the owner), if any. One at a time keeps
    the free GPU and AI quotas for that video."""
    for s_, x in st["videos"].items():
        if x.get("kind") == "doc_short":  # (a Short goes along beside a film and never keeps one waiting: 26 Dec 2026)
            continue
        if x.get("step") not in ("done", "stopped", "script_review", "cast_review", "film_review", *POSTING) \
                and not (x.get("step") == "waiting_retry" and x.get("retry_step") in POSTING) and not x.get("waiting"):
            return s_
    return None


def people_sync(st):
    """data/people.json brought up to date with this state and the ledger (studio/people.py); returns it."""
    from studio import people, variety
    path = os.path.join(ROOT, "data", "people.json")
    try:
        people.sync(st, variety.load_ledger(), path=path)
    except Exception as e:  # (never stops a round; the registry is rebuilt from the records next time)
        print(f"[conductor] people registry: {type(e).__name__} {e}", flush=True)
    return people.load(path)


def current(st, arg=""):
    """The video a command is about: one named in the command (/approve notebooklm), else the current one if it is
    waiting for the owner, else the one that has waited longest. Lets a Short and a film wait at the same time."""
    vids = st["videos"]
    if TARGET["slug"] in vids:
        return TARGET["slug"], vids[TARGET["slug"]]
    words = arg.lower().split()
    exact = [s for s in vids if s in words]  # "/approve typingmind" must not pick "short-typingmind"
    if exact:
        return exact[0], vids[exact[0]]
    named = [s for s in vids if words and any(w in s for w in words) and vids[s].get("step") not in ("done", "stopped")]
    if named:
        return named[0], vids[named[0]]
    c = st.get("current")
    if c in vids and vids[c].get("waiting"):
        return c, vids[c]
    waiting = sorted((x.get("since", ""), s) for s, x in vids.items() if x.get("waiting"))
    if waiting:
        return waiting[0][1], vids[waiting[0][1]]
    return (c, vids[c]) if c in vids else (None, None)


TARGET = {"slug": None}  # "@<slug>" in a command (the website adds it): exactly which video it is about


def cmd(st, text):
    ANSWERING["on"] = True
    words = text.split()
    tagged = [w[1:] for w in words[1:] if w.startswith("@") and w[1:] in st["videos"]]
    TARGET["slug"] = tagged[0] if tagged else None
    text = " ".join(w for w in words if not (w.startswith("@") and w[1:] in st["videos"]))
    try:
        return _cmd(st, text)
    finally:
        ANSWERING["on"] = False
        TARGET["slug"] = None


def _cmd(st, text):
    parts = text.strip().split(maxsplit=1)
    c, arg = parts[0].lower().split("@")[0], (parts[1] if len(parts) > 1 else "")
    slug, v = current(st, arg if c in ("/approve", "/stop") else "")
    if c in ("/start", "/menu"):
        from studio import menu
        notify.telegram("What would you like to know? (The studio also sends its own updates, and a link when a "
                        "film is ready.)", keyboard=menu.keyboard(SITE))
    elif c.startswith("/menu_"):
        menu_answer(st, c[len("/menu_"):], arg)
    elif c == "/help":
        say(__doc__.split("Owner commands (Telegram):")[1].strip())
    elif c == "/build":  # the owner's own idea for a new feature: the builder makes it (studio/builder.py)
        if not arg.strip():
            say("Tell me what to build, e.g. /build a ticking bomb timer graphic for deadlines")
        else:
            write_file("ops/BUILD", arg.strip()[:300] + f"\n# {NOW}\n")
            commit_push("Conductor: build request")
            dispatch("builder.yml")  # (a push made with the workflow token starts no workflow by itself)
            say(f"🛠 Building it: {arg.strip()[:200]}\nI'll message you when it's ready (or if it can't be done "
                "safely).")
    elif c == "/takedown":  # a real person asks to be removed / a fact must be corrected (studio/takedown.py)
        from studio import takedown, variety, shorts_queue
        led = variety.load_ledger()
        q = shorts_queue.load()
        msg = takedown.run(st, led, arg, queue=q, people_path=os.path.join(ROOT, "data", "people.json"))
        variety.save_ledger(led)
        json.dump(q, open(shorts_queue.Q, "w"), indent=1, ensure_ascii=False)
        commit_push("Conductor: takedown")
        say(msg)
    elif c == "/site":
        SITE_DIRTY["on"] = True  # also refresh the review files
        say(f"🔗 The studio website: {SITE}")
    elif c == "/status":
        lines = [f"Studio {'PAUSED' if st['paused'] else 'running'}."]
        for s, x in st["videos"].items():
            lines.append(f"- {x.get('title', s)}: {x['step']}" + (f" (waiting for {x['waiting']})" if x.get("waiting")
                                                                    else ""))
        say("\n".join(lines) if len(lines) > 1 else lines[0] + " No videos yet. Send /topics.")
    elif c == "/pause":
        st["paused"] = True
        say("⏸ Paused. Running jobs finish, nothing new starts. /resume to continue.")
    elif c == "/resume":
        st["paused"] = False
        say("▶️ Resumed.")
    elif c == "/topics":
        step_cmd("research.py", "topics")
        commit_push("Conductor: find topics")
        st["topics_run"] = dispatch("studio_step.yml")
        say("🔎 Looking for new story ideas. I'll send a list in a few minutes.")
    elif c == "/pick" or c == "/make":
        if c == "/pick":
            try:
                k = int(arg)
                if k < 1:  # (/pick 0 must not quietly take the last idea)
                    raise IndexError
                t = st.get("topics", [])[k - 1]
            except (ValueError, IndexError):
                say("Send /pick with a number from the list, e.g. /pick 2")
                return
            name, product = t["name"], t["product"]
        else:
            if "|" not in arg:
                say("Send it like this: /make Danny Postma | HeadshotPro")
                return
            name, product = (x.strip() for x in arg.split("|", 1))
        from studio import people
        ok, why = people.check(name, product, reg=people_sync(st), owner=True)
        if not ok:  # (published, being made, or asked to be removed: never twice)
            say(f"🙅 Not starting {name}: {why}.")
            return
        queue_or_start(st, {"kind": "long", "name": name, "product": product})
    elif c == "/retry":
        w = [(s_, x) for s_, x in st["videos"].items()
             if x.get("step") == "waiting_retry" or str(x.get("step", "")).endswith("_failed")]
        if not w:
            say("Nothing is waiting for a retry.")
            return
        for s_, x in w:
            revive(x)
        say("🔁 Retrying now: " + ", ".join(x.get("title", s_) for s_, x in w))
    elif c == "/queue":
        q = st.get("queue", [])
        say("🗂 Queue: " + ("empty" if not q else "\n" + "\n".join(
            f"{i}. {x['name']} ({'tool Short' if x.get('kind') == 'tool_short' else 'long video'})"
            for i, x in enumerate(q, 1))))
    elif c == "/approve":
        if not v or not v.get("waiting"):
            say("Nothing is waiting for approval right now. /status to see where things are.")
        elif v["step"] == "film_review" and v.get("kind") == "doc_short":  # (as other Shorts: into the calendar, uploaded on its day)
            from studio import shorts_queue
            sb = json.load(open(os.path.join(ROOT, "episodes", slug, "storyboard.json")))
            q = shorts_queue.load()
            if slug not in {i["id"] for i in q["items"]}:
                q["items"].append({"id": slug, "kind": "own", "film": None, "tag": v["film_tag"], "asset": f"{sb['film']}_trailer_short.mp4", "title": sb.get("title", slug),
                                   "hook": sb.get("title", ""), "disclaimer": sb.get("disclaimer", ""), "recipe": sb.get("recipe", {}), "status": "queued", "added": NOW[:10]})
                shorts_queue.save(q)
            commit_push(f"Conductor: {slug} into the Shorts calendar")
            say(f"✅ Approved. It's uploaded and published on the next Shorts day ({sum(i['status'] == 'queued' for i in q['items'])} waiting).")
            set_step(v, "done")
        elif v["step"] == "clip_review":
            from studio import shorts_queue
            shorts_queue.enqueue_film(slug, v["clip_tag"])
            say(f"✅ The extra Short from {v.get('title', slug)} is in the Shorts calendar.")
            set_step(v, "done")
        elif v["step"] == "script_review":
            chars = needs_casting(slug)
            if chars:
                say(f"✅ Script approved. New people to cast: {', '.join(chars)}. Making "
                    f"{'voices' if is_cartoon(slug) else 'faces and voices'} (about 1 hour).")
                start_kaggle(st, slug, "cast")
            else:
                say("✅ Script approved. Painting the scenes and recording the voices (about 1-2 hours).")
                start_kaggle(st, slug, "film")
        elif v["step"] == "film_review" and v.get("kind") == "tool_short":
            from studio import shorts_queue
            sb = json.load(open(os.path.join(ROOT, "episodes", slug, "storyboard.json")))
            q = shorts_queue.load()
            q["items"].append({"id": slug, "kind": "tool", "film": None, "tag": v["film_tag"],
                               "asset": f"{sb['film']}_trailer_short.mp4", "title": sb.get("title", slug),
                               "hook": sb.get("hook", ""), "disclaimer": sb.get("disclaimer", ""),
                               "recipe": sb.get("short_recipe", {}), "status": "queued", "added": NOW[:10]})
            shorts_queue.save(q)
            commit_push(f"Conductor: {slug} into the Shorts calendar")
            say(f"✅ Added to the Shorts calendar. {sum(i['status'] == 'queued' for i in q['items'])} Shorts waiting.")
            set_step(v, "done")
        elif v["step"] == "film_review":
            from studio import variety
            led = variety.load_ledger()
            sb = json.load(open(os.path.join(ROOT, "episodes", slug, "storyboard.json")))
            if slug not in {x["slug"] for x in led["videos"]}:
                led["videos"].append({"slug": slug, "kind": "long", "title": sb.get("title", slug),
                                      "subject": v["name"], "made": NOW[:10], "youtube_id": None,
                                      "recipe": sb["recipe"], "features": variety.features(sb), "results": {}})
            ch_p = os.path.join(ROOT, "episodes", slug, "thumb_choice.json")
            try:  # remember which thumbnail recipe went out, so its clicks teach the planner (never blocks the OK:
                ch = json.load(open(ch_p))  # e.g. /thumb 3 when only 2 thumbnails could be made)
                opts = ch.get("options") or []
                n = int(sb.get("thumbnail_pick") or ch.get("chosen") or 1)
                o = next((x for x in opts if x.get("n") == n), None) or (opts[n - 1] if 0 < n <= len(opts) else {})
                for x in led["videos"]:
                    if x["slug"] == slug and o:
                        x["thumb"] = {k: o.get(k) for k in ("layout", "emotion", "text", "light", "accent")}
            except (OSError, ValueError, TypeError, AttributeError) as e:
                print(f"[conductor] thumbnail recipe: {type(e).__name__} {e}", flush=True)
            variety.save_ledger(led)
            try:  # which playbook rules this film used, so its results can keep or drop them
                from studio import strategist
                used = strategist.record_use(slug)
                led = variety.load_ledger()
                for x in led["videos"]:
                    if x["slug"] in (slug, f"{slug}-trailer"):  # (its Short was written with the same rules)
                        x["playbook_rules"] = used
                variety.save_ledger(led)
            except Exception as e:
                print(f"[conductor] playbook: {type(e).__name__} {e}", flush=True)
            sp = os.path.join(ROOT, "data", "settings.json")
            cfg = json.load(open(sp)) if os.path.exists(sp) else {}
            if v.get("kind", "long") == "long" and not cfg.get("films_autopilot"):
                cfg["films_autopilot"] = True  # the first approved film proves the pipeline: from now on, films
                json.dump(cfg, open(sp, "w"), indent=1)  # start by themselves (FILMS_PER_MONTH)
            if os.environ.get("YT_READY"):
                say("✅ Film approved. Uploading the film and its Short to YouTube...")
                write_file("episodes/UPLOAD", f"{slug}\n{v['film_tag']}\n{v.get('thumbs_tag', '')}\n# {NOW}\n")
                commit_push(f"Conductor: upload {slug}")
                set_step(v, "upload", dispatch("film_upload.yml"))
            else:  # keep it waiting: once the YouTube keys are in, /approve again uploads it
                say("✅ Film approved, but YouTube isn't connected yet (its 3 GitHub secrets, see "
                    "docs/YOUTUBE_SETUP.md). Add it, then approve again and I'll upload it.")
        elif v["step"] == "cast_review":
            say("Pick voices first, e.g. /cast tony 2" if is_cartoon(slug) else "Pick faces and voices first, e.g. /cast tony 2 1")
    elif c == "/change" and v and v["step"] == "film_review" and v.get("kind") == "doc_short":
        from studio import remake
        start_remake(st, slug, ["short"], remake.parse(arg)[1])
    elif c == "/change" and v and v["step"] == "film_review" and v.get("kind", "long") == "long":
        from studio import remake
        parts, note = remake.parse(arg)
        if not parts:  # (owner, 18 Dec 2026: ask which part he didn't like)
            st["again"] = {"slug": slug, "note": note}
            kb = {"inline_keyboard": [
                [{"text": "🎬 Long film", "callback_data": "m:again_film"},
                 {"text": "📱 Short", "callback_data": "m:again_short"}],
                [{"text": "🖼 Thumbnail", "callback_data": "m:again_thumb"},
                 {"text": "🔤 Title", "callback_data": "m:again_title"},
                 {"text": "📝 Description", "callback_data": "m:again_desc"}],
                [{"text": "♻️ Everything, fresh", "callback_data": "m:again_all"}]]}
            notify.telegram("What don't you like? Tap the part to redo" + (f" (your note: \"{note[:200]}\")"
                            if note else " (you can send /change <what's wrong> first to add a note)") + ".",
                            keyboard=kb)
            return
        start_remake(st, slug, parts, note)
    elif c == "/change":
        if not v or v["step"] not in ("script_review", "film_review"):
            say("There's no script or film waiting for changes right now.")
        elif not arg:
            say("Tell me what to change, e.g. /change make the ending shorter and add the $9 price")
        elif v["step"] == "script_review":
            say("✏️ Rewriting the script with your notes. You'll get the new version soon.")
            start_write(st, slug, arg)
        else:
            say("✏️ Working out which lines and pictures to redo for your notes...")
            from studio import writer
            got = writer.revise(slug, arg)
            lines, shots, staged = got[0], got[1], (got[2] if len(got) > 2 else [])
            if not lines and not shots and not staged:
                say("I couldn't turn that into changes to specific lines or pictures. Could you say which part?")
                return
            if not lines and not shots:  # drawn films: only how the characters act changed - a new cut draws it
                say(f"Changing how the characters act in {len(staged)} scene(s), then cutting again.")
                start_cut(st, slug)
                return
            say(f"Redoing {len(lines)} line(s) and {len(shots)} picture(s), then cutting again.")
            start_kaggle(st, slug, "film", lines=",".join(lines) or "none", shots=",".join(shots) or "none")
    elif c == "/publish":
        target = next((x for x in reversed(list(st["videos"].values())) if x["step"] == "done"), None)
        p = os.path.join(ROOT, "episodes", [k for k, x in st["videos"].items() if x is target][0], "upload.json") \
            if target else None
        if not p or not os.path.exists(p):
            say("Nothing uploaded is waiting to be published.")
            return
        from studio.publish import publish
        say(publish(json.load(open(p))))
    elif c == "/tools":
        step_cmd("tool_shorts.py", "topics")
        commit_push("Conductor: find AI tools for Shorts")
        st["tools_run"] = dispatch("studio_step.yml")
        say("🔎 Looking for AI tools worth an honest Short. List in a few minutes.")
    elif c == "/toolshort":
        tools = st.get("tools", [])
        tool = tools[int(arg) - 1]["tool"] if arg.isdigit() and 0 < int(arg) <= len(tools) else arg.strip()
        if not tool:
            say("Send /tools for ideas, then /toolshort 2 - or name one: /toolshort Perplexity")
            return
        if not tool_shorts_on():  # (paused by the owner, 15 Dec 2026: long films only)
            say("AI-tool Shorts are paused right now; the studio is making long films only.")
            return
        queue_or_start(st, {"kind": "tool_short", "name": tool})
    elif c == "/shorts":
        from studio import shorts_queue
        q = shorts_queue.load()["items"]
        nxt = shorts_queue.next_due()
        say(f"📱 {shorts_queue.per_week()} Shorts a week. Queued: {sum(i['status'] == 'queued' for i in q)}, "
            f"uploaded: {sum(i['status'] == 'uploaded' for i in q)}.\n"
            + "\n".join(f"• {i['title']}" for i in q if i["status"] == "queued")[:1500]
            + (f"\nDue today: {nxt['title']}" if nxt else ""))
    elif c == "/thumb":
        if not v or v["step"] != "film_review" or arg.strip() not in ("1", "2", "3"):
            say("Use it while a film is waiting for your OK, like: /thumb 2")
            return
        p = os.path.join(ROOT, "episodes", slug, "storyboard.json")
        sb = json.load(open(p, encoding="utf-8"))
        sb["thumbnail_pick"] = int(arg.strip())
        json.dump(sb, open(p, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        commit_push(f"Conductor: thumbnail {arg.strip()} for {slug}")
        say(f"🖼 Thumbnail {arg.strip()} it is. /approve when you're happy with the film.")
    elif c == "/cast":
        m = re.match(r"(\w+)\s+(\d)(?:\s+(\d))?", arg)
        cartoon = bool(v) and is_cartoon(slug)
        if not v or v["step"] != "cast_review" or not m or not (m.group(3) or cartoon):
            say("Use it while casting is waiting, like: /cast tony 2 1  (face 2, voice 1)")
            return
        cid, face, voice = m.group(1).lower(), int(m.group(2)), int(m.group(3) or m.group(2))
        if cartoon:  # drawn characters have no painted face: "/cast tony 2" or "/cast tony 0 2" = voice 2
            face = 0
        if not 1 <= voice <= 3:
            say("Voices are numbered 1 to 3, like: /cast tony 2 1  (face 2, voice 1)")
            return
        v.setdefault("cast_picks", {})[cid] = [face, voice]
        left = [x for x in needs_casting(slug) if x not in v["cast_picks"]]
        if left:
            say(f"Got it for {cid}. Still to pick: {', '.join(left)}")
        else:
            say("🎭 All picked. Saving the cast, then painting and recording (about 1-2 hours).")
            apply_cast(st, slug)
            start_kaggle(st, slug, "film")
    elif c == "/stop":
        if not v:
            say("Nothing to stop right now. /status to see where things are.")
        elif v.get("step") in ("done", *POSTING) or (v.get("step") == "waiting_retry"
                                                     and v.get("retry_step") in POSTING):
            # (an approved film is never cut off halfway on YouTube; a finished one stays as it is)
            say(f"{v.get('title', slug)} is already approved and {'on YouTube' if v.get('step') == 'done' else 'being uploaded'}"
                "; it can't be stopped from here. Pause the studio with /pause if you need to.")
        elif v.get("step") == "clip_review":  # "No" to the extra Short: the film itself stays as it is
            set_step(v, "done")
            say(f"👍 Skipped the extra Short from {v.get('title', slug)}.")
        elif v:
            if v.get("run"):  # stop its running job too (a Kaggle film job would otherwise use GPU for hours)
                gh("run", "cancel", str(v["run"]), "--repo", REPO, check=False)
            v["note"] = v.get("note") or "stopped by the owner"
            set_step(v, "stopped")
            st["current"] = None
            say(f"🛑 Stopped {v.get('title', slug)}.")
    else:
        say("I didn't understand that. Send /help for the list of commands.")


def apply_cast(st, slug):
    """Copy the picked face and voice from the casting release into char_bank/ and voice_bank/."""
    import zipfile
    v = st["videos"][slug]
    tmp = "/tmp/cast_dl"
    gh("release", "download", v["cast_tag"], "--repo", REPO, "-p", "outputs.zip", "-D", tmp, "--clobber")
    z = zipfile.ZipFile(os.path.join(tmp, "outputs.zip"))
    p = os.path.join(ROOT, "episodes", slug, "storyboard.json")
    sb = json.load(open(p))
    for cid, (face, voice) in v["cast_picks"].items():
        fname, vname = f"{slug}_{cid}.png", f"{slug}_{cid}.wav"
        if face:  # (cartoon films have no painted face: face 0)
            open(os.path.join(ROOT, "char_bank", fname), "wb").write(z.read(f"out/faces/{cid}_{face - 1}.png"))
        else:
            fname = None
        tag = {1: "", 2: "_b", 3: "_c"}[voice]
        open(os.path.join(ROOT, "voice_bank", vname), "wb").write(z.read(f"out/voice/ref_{cid}{tag}.wav"))
        sb["chars"][cid].update({"face": fname, "voice": vname})
        sb["chars"][cid].pop("cast", None)
        with open(os.path.join(ROOT, "voice_bank", "README.md"), "a") as f:
            f.write(f"| {vname} | {cid}, {slug} | {'owner' if owner_reviews_all() else 'studio'} pick: voice {voice} of 3 "
                    f"({NOW[:10]}) |\n")
    json.dump(sb, open(p, "w"), indent=1, ensure_ascii=False)
    subprocess.run(["git", "add", "char_bank", "voice_bank"], cwd=ROOT)
    commit_push(f"Cast for {slug}")


FILMS_PER_MONTH = 4  # a minimum goal, not a limit (owner, 20 Dec 2026: "minimum 4 videos a month or more")
FILM_GAP_DAYS = 0    # (owner, 20 Dec 2026: the next film starts as soon as the last one is made)
MAX_WAITING = 2      # films waiting for the owner's OK before the studio pauses making more


# ---------------------------------------------------------------- the owner's daily update (owner, 16 Dec 2026)
STEP_WORDS = {"research": "researching the story", "write": "writing the script", "draft": "writing the script",
              "judge": "checking the script", "cast": "casting faces and voices", "paint": "painting the pictures "
              "and recording the voices", "pick": "choosing the best pictures", "cut": "editing the film",
              "thumb_plan": "planning thumbnails", "thumb_paint": "painting thumbnails", "thumb_make": "making "
              "thumbnails", "upload": "uploading to YouTube", "doc_write": "writing the script", "doc_prepare": "recording the narrator and planning the shots", "doc_paint": "making the pictures", "doc_cut": "cutting and checking the film", "doc_watch": "watching every shot of the film", "doc_draft": "writing the script (with its own AI)", "short_wait": "film uploaded, its Short follows in about an hour", "short_upload": "uploading the Short", "film_review": "ready: waiting for your OK",
              "clip": "checking the best moment for a Short", "clip_review": "a Short waiting for your OK"}
HOURS_LEFT = {"research": 26, "write": 25, "draft": 25, "judge": 17, "cast": 16, "paint": 14, "pick": 7, "cut": 6.5,
              "thumb_plan": 3, "thumb_paint": 2.5, "thumb_make": 1, "upload": 0.5, "short_wait": 1, "short_upload": 0.5,
              "doc_write": 16, "doc_prepare": 14, "doc_paint": 13, "doc_cut": 4, "doc_watch": 2, "doc_draft": 24}  # typical hours until review
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))


def daily_report(st):
    """Once a day (after 9:00 India time): what is being made, when the next film should reach the owner, what
    comes next. Nothing for the owner to do unless a film waits for them."""
    now = datetime.datetime.now(datetime.timezone.utc)
    today = now.astimezone(IST).date().isoformat()
    if st.get("daily_sent") == today or now.astimezone(IST).hour < 9:
        return
    st["daily_sent"] = today
    lines = progress_lines(st)
    try:  # who watches the watchdog: the conductor does (housekeeping.yml runs it daily)
        wd = json.load(open(os.path.join(ROOT, "data", "watchdog.json")))
        age = (now.replace(tzinfo=None) - datetime.datetime.fromisoformat(wd["checked"].rstrip("Z"))).days
        if age >= 3:
            lines.append(f"• The daily watchdog last ran {age} days ago (GitHub > Actions > 'Housekeeping and "
                         "watchdog' > Enable workflow, if it shows as disabled).")
    except (OSError, ValueError, KeyError):
        pass
    say("\n".join(["🗓️ Daily update"] + lines))


def progress_lines(st, doctor_days=1):
    """What is being made, in plain words, with when each film should reach the owner (daily update and menu)."""
    now = datetime.datetime.now(datetime.timezone.utc)
    when = lambda t: t.astimezone(IST).strftime("%a %d %b, around %I %p").replace(" 0", " ")
    lines = []
    for slug, v in st["videos"].items():
        step = v.get("step", "")
        if step in ("done", "stopped") or (v.get("kind") == "tool_short" and step == "done"):
            continue
        title = v.get("title") or v.get("name") or slug
        if step in ("script_review", "cast_review"):
            continue  # (old pilots waiting on a step the owner no longer reviews)
        if step in ("film_review", "clip_review"):
            lines.append(f"• {title}: ready, waiting for your OK (link: {SITE})")
            continue
        s = v.get("retry_step", step) if step == "waiting_retry" else step
        start = now
        if step == "waiting_retry" and v.get("retry_at"):
            start = max(now, datetime.datetime.fromisoformat(v["retry_at"].rstrip("Z")).replace(
                tzinfo=datetime.timezone.utc))
        elif v.get("since"):
            start = datetime.datetime.fromisoformat(v["since"].rstrip("Z")).replace(tzinfo=datetime.timezone.utc)
        eta = max(now + datetime.timedelta(hours=1), start + datetime.timedelta(hours=HOURS_LEFT.get(s, 4)))
        extra = "" if step != "waiting_retry" else (" (paused for the free AI allowance; continues by itself)"
                                                    if v.get("quota_told") else " (retrying after a hiccup)")
        lines.append(f"• {title}: {STEP_WORDS.get(s, s)}{extra}. Ready for you: {when(eta)}.")
    if not lines:
        cfg = json.load(open(os.path.join(ROOT, "data", "settings.json")))
        if cfg.get("films_autopilot"):
            last = max((v["history"][0][:10] for v in st["videos"].values() if v.get("kind", "long") == "long"
                        and v.get("history") and v.get("step") != "stopped"), default=None)
            nxt = (datetime.date.fromisoformat(last) + datetime.timedelta(days=FILM_GAP_DAYS)) if last else now.date()
            nxt = max(nxt, now.date())
            if st.get("search_failed") and st.get("films_auto_day") == now.date().isoformat() \
                    and st.get("search_tries", 0) < 4:
                at = datetime.datetime.strptime(st["search_next"], "%Y-%m-%dT%H:%M:%SZ").replace(
                    tzinfo=datetime.timezone.utc)
                at = max(at, now + datetime.timedelta(minutes=30))  # (the duty loop picks it up within the hour)
                lines.append(f"• Nothing being made right now. Today's search for the next story couldn't reach "
                             f"the free AI (it was busy); it tries again {when(at)}.")
            elif st.get("search_failed") and st.get("films_auto_day") == now.date().isoformat():
                lines.append("• Nothing being made right now. The free AI was busy all day; the story search "
                             "tries again tomorrow morning.")
            else:
                lines.append(f"• Nothing being made right now. The next story search starts {nxt:%a %d %b}; "
                             "that film should reach you about 2 days later.")
        else:
            lines.append("• Nothing being made right now.")
    month = now.strftime("%Y-%m")
    made = sum(1 for v in st["videos"].values() if v.get("kind", "long") == "long" and v.get("step") in
               ("done", *POSTING, "film_review") and any(h[:7] == month and h.endswith((" film_review", " upload"))
                                                       for h in v.get("history", [])))
    lines.append(f"• This month: {made} film{'s' if made != 1 else ''} made (goal: at least {FILMS_PER_MONTH}; "
                 "more is fine).")
    try:  # what the doctor did in the last day (fixes are normal commits; a developer can undo them)
        dl = json.load(open(os.path.join(ROOT, "data", "doctor_log.json")))
        since = (now - datetime.timedelta(days=doctor_days)).replace(tzinfo=None).isoformat()
        for x in [x for x in dl["visits"] if x["at"] >= since and x.get("kind") in ("code", "config", "revert",
                                                                                   "external")][-3:]:
            what = "fixed" if x.get("commit") else ("needs a person" if x["kind"] == "external" else "looked at")
            lines.append(f"• 🩺 Self-repair {what}: {x.get('diagnosis', '')[:160]}")
    except Exception:
        pass
    try:
        from studio import shorts_queue
        q = [i for i in shorts_queue.load()["items"] if i["status"] == "queued"]
        if q:
            lines.append(f"• Shorts waiting to post: {len(q)} (next: {q[0]['title'][:60]})")
    except Exception:
        pass
    return lines


def keep_films_coming(st):
    """Owner, 15 Dec 2026: fully automatic. When no long film is being made, find stories and start the best
    documented one by itself - one after another (owner, 20 Dec 2026: at least FILMS_PER_MONTH a month, more is
    fine), pausing only while MAX_WAITING films wait for his OK."""
    sp = os.path.join(ROOT, "data", "settings.json")
    auto = json.load(open(sp)).get("films_autopilot") if os.path.exists(sp) else False
    # also on once any film reached the owner and was decided (approved, made again, or said no to / dropped):
    # one "no" must never stop the channel
    decided = any(v.get("kind", "long") == "long" and any(" film_review" in h for h in v.get("history", []))
                  and v.get("step") in ("done", "stopped", *POSTING) for v in st["videos"].values())
    if not (auto or decided):
        return
    # a film that only waits for the owner's OK doesn't hold up the next one (18 Dec 2026: publishing is spaced a
    # week apart by studio/upload.py, so making the next film early only means it is ready on time)
    # (an approved film whose upload is waiting to retry - e.g. Zapier's monthly allowance ran out - isn't being
    # made: it must not stop the next films for weeks)
    active = [v for v in st["videos"].values() if v.get("kind", "long") == "long"
              and v.get("step") not in ("done", "stopped", "film_review", *POSTING)
              and not (v.get("step") == "waiting_retry" and v.get("retry_step") in POSTING)]
    if active or st.get("queue") or st.get("topics_run"):
        return
    month = NOW[:7]
    started = sum(1 for v in st["videos"].values() if v.get("kind", "long") == "long"
                  and (v.get("history") or [""])[0][:7] == month and v.get("step") != "stopped")
    waiting = sum(1 for v in st["videos"].values() if v.get("kind", "long") == "long"
                  and v.get("step") == "film_review")
    if waiting >= MAX_WAITING:  # (never a pile of films the owner hasn't watched: they'd go stale)
        return
    # (19 Dec 2026: a search that fails because the free AI is busy is tried again 3 hours later, up to 4 times a
    # day - it used to wait until the next day while the owner's menu said the search had started)
    if st.get("films_auto_day") == NOW[:10] and (st.get("search_tries", 0) >= 4 or NOW < st.get("search_next", "")):
        return
    last = max((v["history"][0][:10] for v in st["videos"].values() if v.get("kind", "long") == "long"
                and v.get("history") and v.get("step") != "stopped"), default="")
    if FILM_GAP_DAYS and last and \
            (datetime.date.fromisoformat(NOW[:10]) - datetime.date.fromisoformat(last)).days < FILM_GAP_DAYS:
        return
    if st.get("films_auto_day") != NOW[:10]:
        st["search_tries"] = 0
    st["films_auto_day"] = NOW[:10]
    st["search_tries"] = st.get("search_tries", 0) + 1
    st["search_next"] = (datetime.datetime.strptime(NOW[:19], "%Y-%m-%dT%H:%M:%S") +
                         datetime.timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
    st["topics_auto"] = True
    step_cmd("research.py", "topics")
    commit_push("Conductor: find the next story")
    st["topics_run"] = dispatch("studio_step.yml")


STORIES_PER_DAY = 5  # (25 Dec 2026: one rejected story used to end the day - five days passed without a film)


def next_free(tried, now=None):
    """When it is worth trying again after a free allowance ran out. Google's daily allowance comes back at midnight in
    California (8:00 UTC in winter, 7:00 in summer), the others at midnight UTC or on a rolling clock."""
    from zoneinfo import ZoneInfo
    now = now or datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    la = now.replace(tzinfo=datetime.timezone.utc).astimezone(ZoneInfo("America/Los_Angeles"))
    google = ((la + datetime.timedelta(days=1)).replace(hour=0, minute=6, second=0, microsecond=0)).astimezone(datetime.timezone.utc).replace(tzinfo=None)
    if tried and all(re.search(r"voice|tts", t) for t in tried):  # the narrator is Google's alone: nothing before that helps
        return google
    midnight = (now + datetime.timedelta(days=1)).replace(hour=0, minute=20, second=0, microsecond=0)
    return min(google, midnight, now + datetime.timedelta(hours=6))


def research_ok(r):
    """One softer gap is fine for a documentary when the rest is rich (studio/research.py)."""
    from studio import research
    return bool(research.good_enough(r)) and json.load(open(os.path.join(ROOT, "data", "settings.json"))).get("look") != "cartoon"


def own_shorts_on():
    """Shorts made for their own sake (data/settings.json "own_shorts")."""
    try:
        return bool(json.load(open(os.path.join(ROOT, "data", "settings.json"))).get("own_shorts"))
    except (OSError, ValueError):
        return False


def keep_shorts_coming(st):
    """Shorts of their own, up to shorts_per_week, beside the films and never in their way: first what was researched already and
    turned out too thin for a film, then stories the search marked as good for a Short. Pauses while 2 wait for the owner."""
    if not own_shorts_on() or st.get("queue") or st.get("topics_run"):  # (a search may be about to bring a film: it goes first)
        return
    own = {s_: v for s_, v in st["videos"].items() if v.get("kind") == "doc_short"}
    if any(v.get("step") not in ("done", "stopped", "film_review", *POSTING) for v in own.values()) or sum(v.get("step") == "film_review" for v in own.values()) >= 2:
        return
    week = (datetime.date.fromisoformat(NOW[:10]) - datetime.timedelta(days=7)).isoformat()
    begun = lambda v: max((h[:10] for h in v.get("history", []) if h.endswith(" doc_write")), default="")  # noqa: E731
    if sum(begun(v) >= week for v in own.values()) >= int(json.load(open(os.path.join(ROOT, "data", "settings.json"))).get("shorts_per_week", 3)):
        return
    b = busy(st)
    if b and (st["videos"][b].get("step") in (*AI_STEPS, "doc_prepare", "doc_paint", "doc_cut", "waiting_retry")):  # (the film needs the free AI itself: its shot plan is made right after the pictures)
        return
    from studio import demand, research
    for s_, v in st["videos"].items():
        if (v.get("wanted") or 0) < demand.LEAST:  # (left-over research about somebody nobody looks for makes a Short nobody is shown: 30 Dec 2026)
            continue
        p = os.path.join(ROOT, "episodes", s_, "research.json")
        early = {h.split()[-1] for h in v.get("history", [])} <= {"research", "doc_write", "waiting_retry", "stopped"}  # (never got as far as the owner)
        if v.get("step") == "stopped" and v.get("kind", "long") == "long" and early and "owner" not in str(v.get("note")) and not v.get("tried_short") and os.path.exists(p):
            v["tried_short"] = True
            if research.short_ok(json.load(open(p, encoding="utf-8"))):
                v.update(kind="doc_short", note="too thin for a film, made as a Short of its own")
                for k in ("fails", "auto_rewrites", "retry_step", "retry_at", "waiting"):
                    v.pop(k, None)
                print(f"[conductor] {s_}: a Short of its own from research that is there", flush=True)
                start_write(st, s_)
                return
    if b:
        return
    pick = pick_story(st, [t for t in st.get("topics") or [] if t.get("format") == "short"], least=4.5)
    if pick:
        start_video(st, {"kind": "doc_short", "name": pick["name"], "product": pick["product"], "urls": pick.get("urls") or [], "wanted": (pick.get("demand") or {}).get("wanted"), "hook": pick.get("hook")})


def pick_story(st, topics, least=5.5):
    """The first story of a list that was never tried before (however the name is written), or None."""
    key = lambda n: re.sub(r"[^a-z]", "", (n or "").lower())
    tried = {key(v.get("name")) for v in st["videos"].values()}
    from studio import people  # (20 Dec 2026: never the same person or product twice)
    reg = people_sync(st)
    # (26 Dec 2026: the stories come compared, best first; one with a weak mark is never started by itself)
    return next((x for x in topics if key(x.get("name")) not in tried and x.get("score", 5.5 if len(x.get("urls") or []) != 1 else 0) >= least
                 and people.check(x["name"], x.get("product", ""), urls=x.get("urls") or (), reg=reg)[0]), None)


def next_story(st):
    """A story turned out too thin: go straight on with the next one from the list, or search again within the hour.
    At most STORIES_PER_DAY a day, so the free AI allowance lasts."""
    if not (json.load(open(os.path.join(ROOT, "data", "settings.json"))).get("films_autopilot")) or st.get("queue"):
        return
    if st.get("stories_day") != NOW[:10]:
        st["stories_day"], st["stories_failed"] = NOW[:10], 0
    st["stories_failed"] += 1
    if st["stories_failed"] >= STORIES_PER_DAY:
        return
    pick = pick_story(st, [x for x in st.get("topics") or [] if x.get("format") != "short"])
    if pick:
        queue_or_start(st, {"kind": "long", "name": pick["name"], "product": pick["product"],
                            "urls": pick.get("urls") or [], "wanted": (pick.get("demand") or {}).get("wanted"), "hook": pick.get("hook")})
        return
    st["search_tries"] = min(st.get("search_tries", 0), 3) if st.get("search_tries", 0) < 99 else st["stories_failed"]
    st["search_next"] = (datetime.datetime.strptime(NOW[:19], "%Y-%m-%dT%H:%M:%S") +
                         datetime.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")


def topics_done(st):
    run = st.get("topics_run")
    if not run:
        return
    status, concl = run_status(run)
    if status != "completed":
        return
    st["topics_run"] = None
    subprocess.run(["git", "pull", "-q"], cwd=ROOT)
    p = os.path.join(ROOT, "data", "topics.json")
    t = json.load(open(p)).get("topics", []) if os.path.exists(p) else []
    if concl != "success" or (os.path.exists(p) and json.load(open(p)).get("made") != NOW[:10]):
        t = []  # the search failed: don't treat yesterday's list as new
    st["topics"] = t
    if st.pop("topics_auto", False):  # the studio looked by itself: start the first story not tried before
        pick = pick_story(st, [x for x in t if x.get("format") != "short"])
        if pick:
            queue_or_start(st, {"kind": "long", "name": pick["name"], "product": pick["product"],
                                "urls": pick.get("urls") or [], "wanted": (pick.get("demand") or {}).get("wanted"), "hook": pick.get("hook")})
            st.pop("no_story_days", None)
            st.pop("search_failed", None)
            st["search_tries"] = 99  # (found: no more searches today)
        elif concl != "success" or not t:  # the search itself failed (busy free AI): tried again in 3 hours
            st["search_failed"] = NOW
            print("[conductor] story search failed; next try after " + st.get("search_next", "?"), flush=True)
        if pick or st.get("search_failed") == NOW:
            pass
        else:  # nothing new today: the search runs again tomorrow (trend subjects rotate in monthly)
            st["no_story_days"] = st.get("no_story_days", 0) + 1
            if st["no_story_days"] % 7 == 5:  # (and again every week while it lasts)
                say("⚠️ For 5 days the story search found no new well-documented person. It keeps looking daily; "
                    "if you know someone, send /make Name | Product.")
        return
    if not t:
        say("I couldn't find good new stories this time. Try /topics later, or /make Name | Product.")
        return
    say("💡 Story ideas:\n" + "\n".join(f"{i}. {x['name']} ({x['product']}): {x['hook']}" for i, x in
                                        enumerate(t, 1)) + "\n\nReply /pick <number>.")


def menu_answer(st, key, arg=""):
    """One of the owner's menu buttons (studio/menu.py)."""
    from studio import menu
    if key.startswith("again_"):  # the answer to "What don't you like?" (a /change without parts)
        ag = st.pop("again", None)
        part = key[len("again_"):]
        v = st["videos"].get((ag or {}).get("slug", ""))
        if not v or v.get("step") != "film_review":
            say("There's no film waiting for changes right now.")
            return
        start_remake(st, ag["slug"], [part], ag.get("note", ""))
        return
    back = {"inline_keyboard": [[{"text": "☰ Menu", "callback_data": "m:open"}]]}
    if key == "open":
        notify.telegram("What would you like to know?", keyboard=menu.keyboard(SITE))
        return
    if key == "progress":
        text = "\n".join(["📊 Progress"] + progress_lines(st, doctor_days=7))
    elif key == "next":
        text = menu.next_film(st, [x for x in progress_lines(st) if "Ready for you" in x or "waiting for your OK"
                                   in x or "story search" in x or "Nothing being made" in x])
    elif key == "pause":
        st["paused"] = not st.get("paused")
        text = ("⏸️ Paused: running jobs finish, nothing new starts. Tap Pause / Resume again to continue."
                if st["paused"] else "▶️ Running again.")
    elif key == "suggest":
        st["awaiting"] = "suggest"
        text = ("✍️ Send the person's name and what they built, like:\nDanny Postma, HeadshotPro\n"
                "The studio researches them; if their story is well documented, it becomes a film.")
    elif key in ("health", "plans", "results", "learned", "ideas", "shorts"):
        try:
            text = getattr(menu, key)(st)
        except Exception as e:
            text = f"Couldn't put that together right now ({type(e).__name__}). Try again later."
    else:
        text = "Tap ☰ Menu to see the options."
    notify.telegram(text[:3900], keyboard=back)


def from_site(text):
    """A button on the studio website opens t.me/<bot>?start=<command, base64url>; Telegram then sends
    '/start <that>'. Turn it back into the command (e.g. '/approve typingmind')."""
    import base64
    m = re.fullmatch(r"/start(?:@\w+)?\s+([A-Za-z0-9_-]+)", text.strip())
    if not m:
        return text
    try:
        c = base64.urlsafe_b64decode(m.group(1) + "=" * (-len(m.group(1)) % 4)).decode()
    except Exception:
        return text
    return c if c.startswith("/") else text


def read_telegram(st):
    tok, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), (os.environ.get("TELEGRAM_CHAT_ID") or "").strip()
    if not tok:
        return []
    if not st.get("bot"):  # the bot's public @username, so the website's buttons can open this chat
        try:
            me = json.loads(urllib.request.urlopen(urllib.request.Request(
                f"https://api.telegram.org/bot{tok}/getMe", headers={"User-Agent": "mm"}), timeout=30).read())
            st["bot"] = me["result"]["username"]
        except Exception as e:
            print(f"[conductor] getMe: {type(e).__name__}", flush=True)
    if not st.get("menu_set"):  # the bot's "/" list shows the menu, so nothing has to be remembered
        try:
            cmds = json.dumps([{"command": "start", "description": "Menu: progress, next film, health, ideas..."},
                               {"command": "menu", "description": "Menu"}])
            urllib.request.urlopen(f"https://api.telegram.org/bot{tok}/setMyCommands?" + urllib.parse.urlencode(
                {"commands": cmds}), timeout=30).read()
            st["menu_set"] = True
        except Exception as e:
            print(f"[conductor] setMyCommands: {type(e).__name__}", flush=True)
    url = f"https://api.telegram.org/bot{tok}/getUpdates?" + urllib.parse.urlencode(
        {"offset": st.get("offset", 0) + 1, "timeout": 0})
    r = {}
    for attempt in range(5):  # Telegram sometimes resets connections from GitHub's machines: retry
        try:
            r = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "mm"}),
                                                  timeout=30).read())
            break
        except Exception as e:
            print(f"[conductor] telegram read attempt {attempt + 1}: {type(e).__name__}", flush=True)
            if getattr(e, "code", None) == 409:  # a webhook was set somewhere: polling would fail forever
                try:
                    urllib.request.urlopen(f"https://api.telegram.org/bot{tok}/deleteWebhook", timeout=30)
                except Exception:
                    pass
            time.sleep(4 * (attempt + 1))
    msgs = []
    for u in r.get("result", []):
        st["offset"] = max(st.get("offset", 0), u["update_id"])
        cb = u.get("callback_query") or {}
        if cb and str((cb.get("message") or {}).get("chat", {}).get("id")) == chat \
                and str(cb.get("data", "")).startswith("m:"):  # a menu button (only the owner's chat)
            msgs.append("/menu_" + re.sub(r"[^a-z_]", "", cb["data"][2:])[:20])
            try:
                urllib.request.urlopen(f"https://api.telegram.org/bot{tok}/answerCallbackQuery?" + urllib.parse.urlencode(
                    {"callback_query_id": cb["id"]}), timeout=20).read()
            except Exception:
                pass
            continue
        m = u.get("message") or {}
        if str(m.get("chat", {}).get("id")) != chat:
            continue  # only the owner's chat is obeyed
        txt = m.get("text", "")
        if txt.startswith("/"):
            msgs.append(from_site(txt))
        elif txt.strip() and st.pop("awaiting", None) == "suggest":  # the answer to "✍️ Suggest a person"
            parts = re.split(r"\s*(?:\||,|\s[-–—]\s|\sfrom\s|\swho built\s|\swith\s)\s*", txt.strip(), maxsplit=1)
            msgs.append(f"/make {parts[0]} | {parts[1]}" if len(parts) == 2 and parts[1] else "/make " + txt.strip())
    return msgs


SHORTS_AHEAD = 4  # keep about this many Shorts ready or being made (about 1-2 weeks at 3 a week)


def owner_reviews_all():
    """Owner, 15 Dec 2026: "I don't want to check anything ... not even the script." By default the owner only sees
    the finished film (approve / make it again / no, and the thumbnail). Script and casting are decided by the
    studio's own checks. data/settings.json "owner_reviews": "all" brings the old script/cast reviews back."""
    p = os.path.join(ROOT, "data", "settings.json")
    return (json.load(open(p)).get("owner_reviews") == "all") if os.path.exists(p) else False


def after_script(st, slug):
    """The script is approved (by the owner, or by the studio's checks): cast new people, or go straight to painting."""
    chars = needs_casting(slug)
    if chars:
        start_kaggle(st, slug, "cast")
    else:
        start_kaggle(st, slug, "film")


CAST_JUDGE = """These are {n} candidate portraits (numbered 1-{n} in order) for an animated character in a polished
modern anime film: {desc}.
Pick the best one: on-model for the description (age, gender, hair, outfit), clean anatomy (eyes, hands, no extra
limbs or melted features), appealing and distinctive face, clean polished anime rendering, no text or watermark.
Return JSON {{"best": <1-{n}>, "why": "short reason"}}"""


def auto_cast(st, slug):
    """Pick each new character's face (vision AI judge) and voice (the cast job ranks voices; take the best that
    sounds different from the other characters' picks) without asking the owner."""
    import zipfile
    from studio import ai
    v = st["videos"][slug]
    tmp = "/tmp/cast_dl"
    gh("release", "download", v["cast_tag"], "--repo", REPO, "-p", "outputs.zip", "-D", tmp, "--clobber")
    z = zipfile.ZipFile(os.path.join(tmp, "outputs.zip"))
    names = set(z.namelist())
    sb = json.load(open(os.path.join(ROOT, "episodes", slug, "storyboard.json")))
    picks = {}
    for cid in needs_casting(slug):
        if sb.get("style") == "cartoon":  # drawn in code: only the voice is picked
            picks[cid] = [0, 1]
            continue
        faces = [z.read(f"out/faces/{cid}_{k}.png") for k in range(6) if f"out/faces/{cid}_{k}.png" in names]
        best = 1
        try:
            r = ai.generate(CAST_JUDGE.format(n=len(faces), desc=sb["chars"][cid].get("desc", cid)), want_json=True,
                            images=faces, max_tokens=300)
            best = max(1, min(len(faces), int(r.get("best", 1))))
            print(f"[cast] {cid}: face {best} ({r.get('why', '')})", flush=True)
        except Exception as e:  # no vision AI today: the first portrait (the cast job already filtered them)
            print(f"[cast] {cid}: judge unavailable ({type(e).__name__}); face 1", flush=True)
        picks[cid] = [best, 1]  # voice 1 = the cast job's best-ranked voice for this character
    v["cast_picks"] = picks
    apply_cast(st, slug)


PEAK_AFTER_DAYS, PEAK_GIVE_UP_DAYS = 7, 30


def check_peaks(st):
    """A week after a film is out, look for the moment viewers watched most and test it as a Short (owner, 15 Dec
    2026: an extra Short only when it is truly the best moment). Once per film; needs YouTube retention data."""
    if busy(st):
        return
    from studio import variety
    led = {x["slug"]: x for x in variety.load_ledger()["videos"]}
    today = datetime.date.today()
    for slug, v in st["videos"].items():
        x = led.get(slug, {})
        if v.get("kind", "long") != "long" or v.get("step") != "done" or v.get("peak") or not v.get("film_tag") \
                or not x.get("youtube_id") or not x.get("published"):
            continue
        if is_cartoon(slug):  # (owner, 19 Dec 2026: a clip cut from the film doesn't make sense to someone who
            v["peak"] = "off: every Short has its own script now"  # never saw it - each film's Short is its own)
            continue
        age = (today - datetime.date.fromisoformat(x["published"][:10])).days
        res = x.get("results", {})
        if age < PEAK_AFTER_DAYS:
            continue
        if len(res.get("retention", [])) < 40 or res.get("views", 0) < 300:
            if age > PEAK_GIVE_UP_DAYS:
                v["peak"] = "not enough viewers"
            continue
        v["peak"] = "checking"
        write_file("ops/PEAK", f"{slug}\n{v['film_tag']}\n# {NOW}\n")
        commit_push(f"Conductor: best-moment check for {slug}")
        set_step(v, "clip", dispatch("shorts_peak.yml"))
        return


def tool_shorts_on():
    """Owner, 15 Dec 2026: long videos only for now; AI-tool Shorts are paused (data/settings.json "tool_shorts")."""
    p = os.path.join(ROOT, "data", "settings.json")
    return bool(json.load(open(p)).get("tool_shorts", True)) if os.path.exists(p) else True


def keep_shorts_fed(st):
    """Owner, 14 Dec 2026: the studio must run without help. When the Shorts calendar plus the AI-tool Shorts in
    the works drop below SHORTS_AHEAD, look for a new AI tool (at most once a day) and queue the best one. The owner
    still watches and approves every Short before it goes into the calendar."""
    if not tool_shorts_on():
        st["queue"] = [x for x in st.get("queue", []) if x.get("kind") != "tool_short"]
        return
    from studio import shorts_queue
    ready = sum(i["status"] == "queued" for i in shorts_queue.load()["items"])
    making = sum(x.get("kind") == "tool_short" for x in st.get("queue", [])) + \
        sum(x.get("kind") == "tool_short" and x.get("step") not in ("done", "stopped") for x in st["videos"].values())
    today = datetime.date.today().isoformat()
    if ready + making >= SHORTS_AHEAD or st.get("tools_run") or st.get("tools_auto_day") == today:
        return
    st["tools_auto_day"] = today
    st["tools_auto"] = True
    step_cmd("tool_shorts.py", "topics")
    commit_push("Conductor: Shorts calendar low - find AI tools")
    st["tools_run"] = dispatch("studio_step.yml")


def tools_done(st):
    run = st.get("tools_run")
    if not run or run_status(run)[0] != "completed":
        return
    st["tools_run"] = None
    subprocess.run(["git", "pull", "-q"], cwd=ROOT)
    p = os.path.join(ROOT, "data", "tool_topics.json")
    st["tools"] = json.load(open(p)).get("tools", []) if os.path.exists(p) else []
    if not st["tools"]:
        if not st.pop("tools_auto", False):
            say("I couldn't find good AI tools this time. Try /tools later, or /toolshort <tool name>.")
        return
    if st.pop("tools_auto", False):  # the studio looked by itself: queue the top tool not already queued
        taken = {x.get("name", "").lower() for x in st.get("queue", [])} | \
                {x.get("name", x.get("title", "")).lower() for x in st["videos"].values()}
        pick = next((t for t in st["tools"] if t.get("tool", "").lower() not in taken), None)
        if pick:
            say(f"🧰 The Shorts calendar is running low, so I'm making an AI-tool Short about {pick['tool']}: "
                f"{pick.get('hook', '')}\nYou'll get it to watch and approve. (/stop short-{slugify(pick['tool'])} to skip it)")
            queue_or_start(st, {"kind": "tool_short", "name": pick["tool"]})
        return
    say("🧰 AI tools for Shorts:\n" + "\n".join(f"{i}. {t['tool']}: {t.get('hook', '')}"
                                              for i, t in enumerate(st["tools"], 1)) + "\n\nReply /toolshort <number>.")


def shorts_day(st):
    """On Shorts days, upload the next Short from the calendar (once a day; after 09:00 India time)."""
    from studio import shorts_queue
    today = datetime.date.today().isoformat()
    if st["paused"] or not os.environ.get("YT_READY") or st.get("shorts_tried") == today:
        return
    if datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None).hour < 4 or not shorts_queue.next_due():
        return
    st["shorts_tried"] = today
    dispatch("shorts_upload.yml")
    print(f"[conductor] today's Short is uploading: {shorts_queue.next_due()['title']}", flush=True)


def adopt_requests(st):
    """ops/ADD_VIDEOS.json: videos prepared outside the conductor (e.g. a rebuilt film, a written Short) to take
    over at a given step. Each: {"slug", "name", "product", "title", "kind", "step", "waiting", tags..., "say"}."""
    p = os.path.join(ROOT, "ops", "ADD_VIDEOS.json")
    if not os.path.exists(p):
        return
    try:
        items = json.load(open(p))
    except Exception as e:
        items = []
        say(f"⚠️ ops/ADD_VIDEOS.json couldn't be read ({type(e).__name__}); ignored.")
    # removed before anything runs, so a bad entry can never make the earlier ones run again every round
    os.remove(p)
    subprocess.run(["git", "rm", "-q", "--cached", "ops/ADD_VIDEOS.json"], cwd=ROOT)
    for x in items:
        try:
            _adopt_one(st, x)
        except Exception as e:
            say(f"⚠️ An ops request failed ({type(e).__name__}: {str(e)[:120]}): {json.dumps(x)[:150]}")


def _adopt_one(st, x):
    if x.get("retry_now"):  # {"retry_now": slug} -> a waiting or failed step runs again at once (after a fix)
        v = st["videos"].get(x["retry_now"])  # + "fetch": true -> a finished Kaggle job is only published again
        if v and x.get("fetch"):
            v["fetch_kernel"] = True
        if v and x.get("redo_lines"):  # "redo_lines": "A23,B04" -> re-record those voices after the pick
            v["redo_lines"] = x["redo_lines"]
        if v and x.get("pending_shots"):  # ["a12", ...] -> repaint those after the next pick
            v["pending_shots"] = x["pending_shots"]
        if v:
            revive(v)
        return
    if x.get("recut"):  # {"recut": slug, "say": "..."} -> the film drawn and edited again from its existing pictures and
        v = st["videos"].get(x["recut"])  # voices (after a drawing fix); the film being made meanwhile is untouched
        if v and v.get("step") in ("cut", "thumbs", "inspect") and v.get("kaggle_tag"):  # (busy: redrawn as soon
            v["recut_after"] = x.get("say") or True                                        #  as this pass is done)
            return
        if v and v.get("step") in ("film_review", "waiting_retry", "inspect", "stopped") and v.get("kaggle_tag"):
            if documentary(v):
                v.pop("waiting", None)
                start_doc(st, x["recut"], "doc_cut")
                return
            v["inspect_round"] = 1
            v.pop("waiting", None)
            v.pop("recut_after", None)  # (this cut is the redraw: never a second one after it)
            if x.get("say"):
                say(x["say"])
            start_cut(st, x["recut"])
        return
    if x.get("stop"):  # {"stop": slug, "why": "..."} -> retire a video (e.g. replaced by a remake)
        v = st["videos"].get(x["stop"])
        if v:
            v.update(step="stopped", waiting=None, note=x.get("why", ""))
        return
    if x.get("restart"):  # {"restart": slug, "step": "research"|"write"|any retryable step} -> pick it up there
        v = st["videos"].get(x["restart"])
        if v:
            for k in ("fails", "auto_rewrites", "stuck_days", "quota_waits", "retry_crashes", "draft_tries",
                      "revoiced", "redone", "pending_shots", "redo_lines", "errors", "error_told"):
                v.pop(k, None)
            if x.get("fresh"):  # start the film over (e.g. a new drawing style): forget its old outputs
                v["look"] = todays_look()
                for k in ("doc_repaired", "doc_redo", "kaggle_tags", "kaggle_tag", "kaggle_args", "film_tag", "thumbs_tag", "thumb_kaggle_tag",
                          "inspect_round", "inspect_note",
                          "qa_repainted", "music_tried", "need_music", "cast_picks", "cast_tag", "fetch_kernel"):
                    v.pop(k, None)
                v["since"] = NOW
            if x.get("look"):  # {"look": "story"} -> from here on in another look (only when the owner asked for it)
                v["look"] = x["look"]
            st["current"] = x["restart"]
            step = x.get("step", "write")
            if step in ("research", "write"):
                (start_research if step == "research" else start_write)(st, x["restart"])
            elif step in RETRYABLE:  # e.g. "cut": start exactly that step again
                v["retry_step"] = step
                if step == "paint" and "lines" in x:  # e.g. {"lines": "music", "shots": "none"}: a partial job
                    v["kaggle_args"] = ["film", x["lines"], x.get("shots", "none")]
                retry(st, x["restart"])
            else:
                say(f"⚠️ Can't restart {x['restart']} at '{step}'.")
        return
    if x.get("change"):  # {"change": slug, "note": "..."} -> rewrite a script waiting for review, like /change
        v = st["videos"].get(x["change"])
        if v and v.get("step") == "script_review":
            say(f"✏️ Rewriting {v.get('title', x['change'])}: {x.get('note', '')}")
            start_write(st, x["change"], x.get("note", ""))
        return
    if x.get("queue"):  # {"queue": true, "kind", "name", "product", "slug"} -> into the queue
        x.pop("queue")
        st.setdefault("queue", []).append(x)
        return
    slug = x.pop("slug")
    msg = x.pop("say", None)
    st["videos"][slug] = {"history": [], **x, "since": NOW}
    st["current"] = st.get("current") or slug
    if msg:
        say(msg)


def main():
    st = load_state()
    try:
        adopt_requests(st)
    except Exception as e:
        print(f"[conductor] add videos: {e}", flush=True)
    try:
        msgs = read_telegram(st)
    except Exception as e:
        print(f"[conductor] telegram: {e}", flush=True)
        msgs = []
    for text in msgs:
        try:
            cmd(st, text)
        except Exception as e:
            say(f"⚠️ Something went wrong with '{text[:40]}': {type(e).__name__}: {str(e)[:200]}")
        save_state(st)
    try:
        topics_done(st)
    except Exception as e:
        print(f"[conductor] topics: {e}", flush=True)
    try:
        b = busy(st)
        if st.get("queue") and not st["paused"] and (
                not b or (st["videos"][b].get("step") == "waiting_retry"
                          and st["queue"][0].get("kind") == "tool_short"
                          and not any(x.get("kind") == "tool_short" and x.get("step") not in ("done", "stopped")
                                      for x in st["videos"].values()))):
            # a short tool Short may go ahead while a long video only waits for tomorrow's free AI
            start_video(st, st["queue"].pop(0))
    except Exception as e:
        print(f"[conductor] queue: {e}", flush=True)
    try:
        tools_done(st)
    except Exception as e:
        print(f"[conductor] tools: {e}", flush=True)
    try:
        if not st["paused"]:
            keep_shorts_fed(st)
            keep_films_coming(st)
            keep_shorts_coming(st)
            check_peaks(st)
    except Exception as e:
        print(f"[conductor] shorts feed: {e}", flush=True)
    try:
        watch_jobs(st)
    except Exception as e:
        print(f"[conductor] watch: {type(e).__name__} {e}", flush=True)
    try:
        help_needed(st)
    except Exception as e:
        print(f"[conductor] help: {type(e).__name__} {e}", flush=True)
    try:
        daily_report(st)
    except Exception as e:
        print(f"[conductor] daily report: {type(e).__name__} {e}", flush=True)
    try:
        shorts_day(st)
    except Exception as e:
        print(f"[conductor] shorts: {e}", flush=True)
    if not st["paused"]:
        for slug in list(st["videos"]):
            try:
                advance(st, slug)
                v = st["videos"][slug]
                v.pop("errors", None)
                if v.pop("_succeeded", None):  # a step finished and its output was used: a clean slate
                    v["fails"] = 0
                    for k in ("retry_crashes", "gpu_waits", "quota_told", "quota_waits", "stuck_days"):
                        v.pop(k, None)
            except Exception as e:
                print(f"[conductor] {slug}: {type(e).__name__} {e}", flush=True)
                v = st["videos"].get(slug, {})
                v.pop("_succeeded", None)
                v["errors"] = v.get("errors", 0) + 1
                if v["errors"] >= 3 and v.get("step") == "waiting_retry":  # restarting the step itself crashes
                    v["errors"] = 0
                    v["retry_crashes"] = v.get("retry_crashes", 0) + 1
                    v["retry_at"] = (datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
                                     + datetime.timedelta(hours=1)).isoformat() + "Z"
                    if v["retry_crashes"] > 24 and v.get("retry_step") not in POSTING:
                        say(f"❌ {v.get('title', slug)}: its {v.get('retry_step')} step couldn't be restarted for a "
                            "day, so this video is dropped and the studio moves on.")
                        v["note"] = f"{v.get('retry_step')} step couldn't be restarted (technical failure)"
                        set_step(v, "stopped")
                elif v["errors"] >= 3 and v.get("step") not in ("done", "stopped", "waiting_retry"):
                    # the same crash every round (e.g. a step's output can't be read): run the step again instead
                    v["errors"] = 0
                    if v.get("step") in RETRYABLE:
                        count_failure(v, slug)
                    elif not v.get("error_told"):
                        v["error_told"] = True
                        say(f"⚠️ {v.get('title', slug)}: something keeps failing at {v.get('step')} "
                            f"({type(e).__name__}). Nothing for you to do; it keeps trying.")
    if st.get("takedown_try", "")[:13] != NOW[:13]:  # a takedown YouTube refused earlier: tried every hour
        try:
            from studio import variety, takedown
            led = variety.load_ledger()
            if any(v.get("takedown_pending") and not v.get("taken_down") for v in led.get("videos", [])):
                st["takedown_try"] = NOW
                done = takedown.retry_pending(led)
                variety.save_ledger(led)
                if done:
                    say("🛡 Now private on YouTube: " + ", ".join(done))
        except Exception as e:
            print(f"[conductor] takedown retry: {type(e).__name__} {e}", flush=True)
    people_sync(st)
    if st.get("archive_day") != NOW[:10]:  # once a day: finished videos older than a month go to data/archive/
        try:
            from studio import cleanup
            n = cleanup.archive_state(st, today=datetime.date.fromisoformat(NOW[:10]),
                                      archive_path=None if ROOT == cleanup.ROOT else
                                      os.path.join(ROOT, "data", "archive", "videos.json"))
            if n:
                print(f"[conductor] archived {n} finished video(s)", flush=True)
        except Exception as e:
            print(f"[conductor] archive: {type(e).__name__} {e}", flush=True)
        st["archive_day"] = NOW[:10]
    save_state(st)
    commit_push(f"Conductor {NOW}")
    if SITE_DIRTY["on"]:  # a new review (or a finished one): rebuild the website with the files to watch
        SITE_DIRTY["on"] = False
        try:
            dispatch("site.yml")
        except Exception as e:
            print(f"[conductor] site: {e}", flush=True)


def code_stamp():
    """A fingerprint of the studio's own code (studio/, engine/)."""
    import hashlib
    h = hashlib.sha1()
    for sub in ("studio", "engine"):
        for f in sorted(os.listdir(os.path.join(ROOT, sub))):
            if f.endswith(".py"):
                h.update(f.encode() + open(os.path.join(ROOT, sub, f), "rb").read())
    return h.hexdigest()


def loop(minutes):
    """Stay on duty for a few hours: check Telegram and the jobs every 2 minutes (replies feel near-instant)."""
    global NOW
    end = time.time() + minutes * 60
    stamp = code_stamp()
    while time.time() < end:
        NOW = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0, tzinfo=None).isoformat() + "Z"
        try:
            merge_driver()
        except Exception:
            pass
        if _git("pull", "-q", "--rebase", "-X", "theirs") != 0:  # never leave a half-done rebase behind
            _git("rebase", "--abort")
        if code_stamp() != stamp:  # new code arrived: restart on it (18 Dec 2026: a shift kept the old code for
            left = max(1.0, (end - time.time()) / 60)  # hours and judged a new film with an old gesture list)
            print(f"[conductor] new code: restarting the shift ({left:.0f} min left)", flush=True)
            os.execv(sys.executable, [sys.executable, os.path.abspath(__file__), "--loop", str(left)])
        try:
            main()
        except Exception as e:
            print(f"[conductor] round failed: {type(e).__name__} {e}", flush=True)
        time.sleep(120)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--loop":
        loop(float(sys.argv[2]))
    else:
        main()
