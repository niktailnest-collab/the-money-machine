"""The studio doctor: reads a failure, and when it is a fixable bug in our own code or workflows, makes the smallest
safe fix, proves it with the tests (including the sandbox simulations), and commits it. Rules: docs/DOCTOR_RULES.md.

python studio/doctor.py <run_id> [<slug> <step>]

Called by doctor.yml: from the conductor when a video's step fails twice, and for scheduled jobs that failed.
Writes data/doctor_log.json. A fix that doesn't help (the same step fails again) is reverted by the next visit.
"""
import collections
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import ai  # noqa: E402

LOG = os.path.join(ROOT, "data", "doctor_log.json")
REPO = os.environ.get("GITHUB_REPOSITORY", "niktailnest-collab/the-money-machine")
ALLOWED = re.compile(r"^(studio|engine|kaggle)/[\w/.-]+\.py$")
# the parts that keep everything else alive, upload to the channel or hold secrets are for a person to change:
# a wrong edit there would silence the studio (conductor), post to YouTube (upload/youtube/zapier) or the doctor itself
# (18 Dec 2026: the conductor may be fixed too - its whole lifecycle is simulated by tests/sandbox, so a wrong edit
# can't pass - but only in small steps; nobody else will be there to fix it once the owner's Claude plan ends)
FORBIDDEN = re.compile(r"^(data|episodes|archive|tests)/|DOCTOR_RULES|(doctor|upload|zapier|youtube|notify|"
                       r"shorts_queue|ai|abtest|playlists|builder|people|takedown|jsonmerge|budget|secrets_scan|"
                       r"cleanup|rulebook)\.py$|\.gitattributes$|\.github/push\.sh$")  # (abtest/playlists change what is on
# YouTube; builder holds the safety checks for code the studio writes itself)
SMALL_ONLY = {"studio/conductor.py": 30}  # at most this many changed lines in these files
# an edit may not add network access, secrets or running other programs (logs can carry text from the web)
RISKY = re.compile(r"os\.environ|getenv|urllib|requests\b|http[s]?://|socket|subprocess|os\.system|popen|"
                   r"base64|eval\(|exec\(|__import__|open\([^)]*['\"]w|shutil\.rmtree|os\.remove|token|secret", re.I)
MAX_FILES, MAX_LINES, MAX_PER_DAY = 3, 80, 2


def run(*cmd, check=False):
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"{' '.join(cmd[:3])}: {r.stderr[-400:]}")
    return r


def load_log():
    try:
        return json.load(open(LOG))
    except Exception:
        return {"visits": []}


def failed_log(run_id):
    r = run("gh", "run", "view", str(run_id), "--repo", REPO, "--log-failed")
    text = re.sub(r"\x1b\[[0-9;]*m", "", r.stdout or r.stderr)
    lines = [ln.split("Z ", 1)[-1] if re.match(r"^\S+\t\S+\t\d{4}-", ln) else ln for ln in text.splitlines()]
    lines = [ln for ln in lines if not re.search(r"it/s\]|s/it\]|Downloading|Loading weights|^\s*$", ln)]
    return "\n".join(lines[-160:])[-12000:]


def signature(log):
    """What failed, without times and numbers: the same problem gets the same signature."""
    tail = [ln for ln in log.splitlines() if re.search(r"Error|Exception|error:|Traceback|exit code", ln)][-4:]
    core = re.sub(r"\d+", "#", " | ".join(tail))[-500:]
    return hashlib.sha1(core.encode()).hexdigest()[:12]


def files_in(log):
    found = []
    for p in re.findall(r'File "[^"]*?/(?:the-money-machine|repo)/([\w/.-]+\.py)"', log):
        if p not in found and os.path.exists(os.path.join(ROOT, p)):
            found.append(p)
    for p in re.findall(r"\b((?:studio|engine|kaggle)/[\w/.-]+\.py)\b", log):
        if p not in found and os.path.exists(os.path.join(ROOT, p)):
            found.append(p)
    return found[-3:]


PROMPT = """You are the maintenance engineer of an automated YouTube studio that runs with nobody watching.
A job failed. Follow these rules exactly:

{rules}

FAILED JOB: workflow run {run_id}{about}
LOG (end):
{log}

{sources}

Return JSON:
{{"kind": "transient" | "external" | "code" | "config",
  "diagnosis": "one plain sentence: what went wrong and why",
  "confidence": 0.0-1.0,
  "edits": [{{"path": "repo-relative file", "search": "exact text that appears ONCE in the file now",
             "replace": "the new text"}}]}}
Only include edits for kind code/config and confidence >= 0.7; otherwise "edits": []."""


def sources_for(paths, workflow=None):
    out = []
    for p in paths + ([workflow] if workflow else []):
        try:
            src = open(os.path.join(ROOT, p), encoding="utf-8").read()
        except Exception:
            continue
        out.append(f"=== {p} ===\n{src[:14000]}")
    return "\n\n".join(out)[:40000]


def apply(edits):
    """Apply search/replace edits within the limits. Returns the changed paths (or raises)."""
    if len({e.get("path") for e in edits}) > MAX_FILES:
        raise ValueError("too many files")
    changed, total = [], 0
    for e in edits:
        p, s, r = e.get("path", ""), e.get("search", ""), e.get("replace", "")
        if p in SMALL_ONLY and len((e.get("search") or "").splitlines()) + len((e.get("replace") or "").splitlines()) \
                > SMALL_ONLY[p]:
            raise ValueError(f"{p}: only small changes are allowed there")
        if not ALLOWED.match(p) or FORBIDDEN.search(p) or os.path.normpath(p) != p or ".." in p.split("/"):
            raise ValueError(f"not allowed to change {p}")  # ("studio/../tests/x.py" would reach the tests)
        risky = lambda t: collections.Counter(m.lower() for m in RISKY.findall(t or ""))  # noqa: E731
        if risky(r) - risky(s):  # (a search that already names a token must not let the edit add a network call)
            raise ValueError(f"edit for {p} adds network, secret or system access")
        full = os.path.join(ROOT, p)
        src = open(full, encoding="utf-8").read()
        if not s or src.count(s) != 1:
            raise ValueError(f"edit for {p} doesn't match exactly once")
        total += max(len(s.splitlines()), len(r.splitlines()))
        open(full, "w", encoding="utf-8").write(src.replace(s, r))
        changed.append(p)
    if total > MAX_LINES:
        raise ValueError(f"change too big ({total} lines)")
    return sorted(set(changed))


def verify():
    """Everything must still compile, parse and pass the tests (sandbox included)."""
    r = run(sys.executable, "-m", "compileall", "-q", "studio", "engine", "kaggle", "tests")
    if r.returncode:
        return f"compile: {r.stdout[-400:]}"
    r = run(sys.executable, "-c", "import glob, yaml; [yaml.safe_load(open(f)) for f in glob.glob('.github/workflows/*.yml')]")
    if r.returncode:
        return f"workflows: {r.stderr[-400:]}"
    r = run(sys.executable, "-m", "pytest", "-q", "-x", "tests")
    if r.returncode:
        return f"tests: {(r.stdout + r.stderr)[-600:]}"
    return None


def revert_previous(log, slug, step):
    """The same step failed again after a doctor fix: that fix didn't help - undo it."""
    day = (datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) - datetime.timedelta(days=2)).isoformat()
    for v in reversed(log["visits"]):
        if v.get("commit") and not v.get("reverted") and v.get("slug") == slug and v.get("step") == step \
                and slug and v["at"] >= day:
            # find the fix by its visit id (its hash changes when it is rebased onto newer commits)
            sha = run("git", "log", "--format=%H", "-1", f"--grep=Doctor-visit: {v.get('id', '-')}").stdout.strip()
            if not sha:
                continue
            r = run("git", "revert", "--no-edit", sha)
            if r.returncode == 0:
                v["reverted"] = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None).isoformat()
                return v["commit"]
            run("git", "revert", "--abort")
    return None


def main(run_id, slug="", step=""):
    log = load_log()
    now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    text = failed_log(run_id)
    sig = signature(text)
    visit = {"at": now.isoformat(timespec="seconds"), "run": str(run_id), "slug": slug, "step": step, "sig": sig,
             "id": hashlib.sha1(f"{now.isoformat()}{run_id}".encode()).hexdigest()[:10]}
    undone = revert_previous(log, slug, step)
    if undone:
        visit.update(kind="revert", diagnosis=f"reverted {undone[:8]}: the step failed again after it")
        log["visits"].append(visit)
        return finish(log, visit, commit_msg=f"Doctor: revert {undone[:8]} (it didn't fix {slug} {step})")
    today = now.date().isoformat()
    if sum(1 for v in log["visits"] if v.get("commit") and v["at"][:10] == today) >= MAX_PER_DAY or \
            any(v.get("sig") == sig and v["at"][:10] == today for v in log["visits"]):
        visit.update(kind="skipped", diagnosis="daily limit, or this problem was already looked at today")
        log["visits"].append(visit)
        return finish(log, visit)
    paths = files_in(text)
    wf = None
    m = re.search(r"\.github/workflows/[\w.-]+\.yml", text)
    if m and os.path.exists(os.path.join(ROOT, m.group(0))):
        wf = m.group(0)
    rules = open(os.path.join(ROOT, "docs", "DOCTOR_RULES.md"), encoding="utf-8").read()
    known = os.path.join(ROOT, "docs", "skills", "KNOWN_FAILURES.md")  # (what really happened before, and what helped)
    rules += "\n\n" + open(known, encoding="utf-8").read() if os.path.exists(known) else ""
    about = f" (video {slug}, step {step})" if slug else ""
    try:
        r = ai.generate(PROMPT.format(rules=rules, run_id=run_id, about=about, log=text,
                                      sources=sources_for(paths, wf) or "(no source file named in the log)"),
                        want_json=True, max_tokens=6000, strong=True)
    except Exception as e:
        visit.update(kind="unavailable", diagnosis=f"the free AI couldn't be reached ({type(e).__name__})")
        log["visits"].append(visit)
        return finish(log, visit)
    visit.update(kind=str(r.get("kind", "?"))[:12], diagnosis=str(r.get("diagnosis", ""))[:300],
                 confidence=r.get("confidence"))
    edits = [e for e in (r.get("edits") or []) if isinstance(e, dict)]
    if not os.path.isdir(os.path.join(ROOT, "tests", "sandbox")):
        edits = []  # no whole-lifecycle tests to prove a change: diagnose only
        visit["note"] = "diagnosis only (no sandbox tests)"
    for attempt in range(2):  # a second try learns from why the first fix was rejected
        if not (r.get("kind") in ("code", "config") and edits and float(r.get("confidence") or 0) >= 0.7):
            break
        try:
            changed = apply(edits)
            problem = verify()
        except Exception as e:
            changed, problem = [], f"{type(e).__name__}: {e}"
        if not problem:
            visit["files"] = changed
            log["visits"].append(visit)
            return finish(log, visit, commit_msg=f"Doctor: {visit['diagnosis'][:150]}", files=changed)
        run("git", "checkout", "--", ".")
        visit["rejected"] = problem[:300]
        if attempt == 0:
            try:
                r = ai.generate(PROMPT.format(rules=rules, run_id=run_id, about=about, log=text,
                                              sources=sources_for(paths, wf) or "(no source file named in the log)")
                                + f"\n\nYOUR PREVIOUS FIX WAS REJECTED by the safety checks: {problem[:1500]}\n"
                                  "Give a different, smaller fix that passes them, or no edits if unsure.",
                                want_json=True, max_tokens=6000, strong=True)
                edits = [e for e in (r.get("edits") or []) if isinstance(e, dict)]
            except Exception:
                break
    # not fixed: the same problem on two different days needs a person (studio/conductor.py tells the owner how)
    days = {v["at"][:10] for v in log["visits"] if v.get("sig") == sig and not v.get("files")} | {today}
    if r.get("kind") in ("code", "config", "external") and len(days) >= 2:
        visit["needs_human"] = True
    log["visits"].append(visit)
    return finish(log, visit)


def finish(log, visit, commit_msg=None, files=()):
    log["visits"] = log["visits"][-200:]
    if commit_msg:
        visit["commit"] = "pending"
    json.dump(log, open(LOG, "w"), indent=1, ensure_ascii=False)
    if commit_msg:
        run("git", "add", LOG, *files)
        r = run("git", "commit", "-qm", commit_msg + "\n\nRules: docs/DOCTOR_RULES.md. Undo: git revert this commit."
                f"\nDoctor-visit: {visit.get('id', '-')}")
        visit["commit"] = run("git", "rev-parse", "HEAD").stdout.strip() if r.returncode == 0 else None
        json.dump(log, open(LOG, "w"), indent=1, ensure_ascii=False)  # (saved by the workflow's next commit)
    print(json.dumps(visit, indent=1, ensure_ascii=False), flush=True)
    return visit


if __name__ == "__main__":
    main(*sys.argv[1:4])
