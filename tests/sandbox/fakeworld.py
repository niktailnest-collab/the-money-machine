"""The sandbox's fake world: runs the REAL studio/conductor.py round after round with every outside service faked.

Nothing here touches the network, GitHub, Kaggle, Telegram or YouTube:
  - `gh` (workflow run / run list / view / cancel, release list / download) is answered by FakeWorld.gh
  - git is faked (every command succeeds and is recorded), or real against a temp bare repo (real_git=True)
  - Telegram: the owner's commands come from world.inbox, messages to the owner land in world.sent
  - time: a simulated clock drives conductor.NOW and every datetime.now()/date.today() the conductor uses
  - each dispatched run finishes after its scenario's length and writes the files the real step would write
    (research.json v2, the Kaggle draft outputs.zip, writer_log.json, pick_report.md, thumb_choice.json, upload.json,
    film / thumbs / kaggle-* releases, data/topics.json)
See README.md in this folder for how to add a scenario.
"""
import datetime as _dt
import io
import json
import os
import subprocess as _sp
import sys
import types
import zipfile
from dataclasses import dataclass, field
from typing import Callable

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from studio import conductor as C  # noqa: E402
from studio import notify, shorts_queue, storyboard, strategist, variety, writer  # noqa: E402

UTC = _dt.timezone.utc
START = _dt.datetime(2027, 1, 4, 5, 0)  # a Monday, 10:30 in India (after the daily report hour)

# the files a finished film flows through, in order (the long-video pipeline, owner reviews only the film)
LIFECYCLE = ["research", "draft", "judge", "paint", "pick", "cut", "thumb_plan", "thumb_paint", "thumb_make",
             "inspect", "film_review", "upload", "done"]
INSPECTION = {"problems": [], "actions": {"repaint": [], "recut": False, "rethumb": False}, "missed": []}

STORYBOARD = {
    "kind": "long", "title": "The Weekend App", "film": "weekend_app", "subject": "Tony Dinh / TypingMind",
    "recipe": {"look": "anime", "music": "lofi"},
    "chars": {"narr": {"name": "", "cast": False}, "tony": {"name": "Tony", "cast": True, "face": "f.png",
                                                             "voice": "v.wav"}},
    "lines": [{"id": "A01", "spk": "narr", "text": "It started on a weekend."},
              {"id": "A02", "spk": "tony", "text": "Let's ship it."}],
    "beats": [{"chapter": [1, "The weekend"], "lines": ["A01", "A02"], "shots": ["a01"]}],
    "shorts": [],
}
THUMB_CHOICE = {"chosen": 1, "judge": {"why": "clear face"},
                "options": [{"n": 1, "layout": "face-left", "words": "WEEKEND", "emotion": "shock", "text": "big",
                             "light": "warm", "accent": "red"}]}


def iso(t):
    return t.replace(microsecond=0).isoformat() + "Z"


def approve(world, slug, v):
    """Default owner: approves every film that reaches film_review, naming it the way the website does."""
    return [f"/approve @{slug}"]


@dataclass
class Scenario:
    """What the outside world does.

    plan: step -> outcome of every attempt (a str), or a list for attempts 1, 2, ... (then "success").
      Outcomes: success | fail (the run fails; Kaggle ERROR is the same) | quota (fails and writes
      data/ai_exhausted.json, like a 429 from every free AI) | hang (never finishes unless cancelled) |
      crash (succeeds but its output makes the conductor's completion handler raise) | partial (Kaggle draft only:
      outputs.zip without storyboard.json) | fail_after_upload (upload only: the film reached YouTube, then the run
      failed; upload.json with the id was saved)
    hide: workflow -> dispatch numbers (1-based) whose run starts but never shows up in `gh run list`
    minutes: step -> how long its run takes (default 60)
    owner: called when a video waits in film_review; returns the owner's commands (default: /approve @slug)
    problems: what the script checker (storyboard.check) reports
    on_round: optional hook(world) called before each round (e.g. another workflow pushing)
    """
    plan: dict = field(default_factory=dict)
    hide: dict = field(default_factory=dict)
    minutes: dict = field(default_factory=dict)
    owner: Callable = approve
    problems: list = field(default_factory=list)
    on_round: Callable = None

    def outcome(self, step, n):
        p = self.plan.get(step, "success")
        if isinstance(p, str):
            return p
        return p[n - 1] if n <= len(p) else "success"


@dataclass
class Run:
    id: int
    workflow: str
    step: str
    slug: str
    created: _dt.datetime
    end: _dt.datetime  # None = hangs
    outcome: str
    visible: bool
    status: str = "in_progress"
    conclusion: str = ""
    had_upload: bool = False  # upload runs: upload.json with a film id was already there at checkout


class FakeWorld:
    def __init__(self, root, monkeypatch, scenario=None, real_git=False, step=_dt.timedelta(minutes=30)):
        self.root, self.mp, self.real_git, self.step = str(root), monkeypatch, real_git, step
        self.scenario = scenario or Scenario()
        self.now = START
        self.runs, self.releases, self.attempts, self.dispatches = {}, [], {}, {}
        self.inbox, self.sent, self.commits, self.cancelled = [], [], [], []
        self.youtube_uploads, self.answered, self.log = [], set(), []
        self.inspection = json.loads(json.dumps(INSPECTION))  # what the fake final check reports
        self.push_rejects = self.pull_conflicts = 0
        self.topic_n = 0
        self.hour_gap, self.short_uploads, self.script_problems, self.reports, self.gaps, self.claims, self.short_s = False, [], [], [], {}, {}, []
        if not real_git:
            self.populate(self.root)
        self._patch()

    # ------------------------------------------------------------ fixture files
    @staticmethod
    def populate(root):
        def w(p, data):
            p = os.path.join(root, p)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w").write(data if isinstance(data, str) else json.dumps(data, indent=1))
        w("data/settings.json", {"shorts_per_week": 3, "tool_shorts": False, "owner_reviews": "film",
                                 "films_autopilot": False})
        w("data/videos.json", {"videos": []})
        w("kaggle/RUN", "")
        w("ops/README.md", "one-off requests to the conductor\n")
        w("episodes/README.md", "episodes\n")
        w("voice_bank/README.md", "| file | who | note |\n")
        os.makedirs(os.path.join(root, "char_bank"), exist_ok=True)

    def file(self, path, data=None):
        """Read (data=None) or write a file under the sandbox ROOT."""
        p = os.path.join(self.root, path)
        if data is None:
            return open(p).read()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w").write(data if isinstance(data, str) else json.dumps(data, indent=1))

    def state(self):
        p = os.path.join(self.root, "data", "state.json")
        return json.load(open(p)) if os.path.exists(p) else {"videos": {}}

    def video(self, slug):
        return self.state()["videos"].get(slug)

    def settings(self):
        return json.load(open(os.path.join(self.root, "data", "settings.json")))

    # ------------------------------------------------------------ patching the conductor's touch points
    def _patch(self):
        mp, w = self.mp, self

        class FDT(_dt.datetime):
            @classmethod
            def now(cls, tz=None):
                return w.now.replace(tzinfo=UTC).astimezone(tz) if tz else w.now

            @classmethod
            def utcnow(cls):
                return w.now

        class FD(_dt.date):
            @classmethod
            def today(cls):
                return w.now.date()

        fake_dt = types.SimpleNamespace(datetime=FDT, date=FD, timedelta=_dt.timedelta, timezone=_dt.timezone)
        mp.setattr(C, "datetime", fake_dt)
        mp.setattr(shorts_queue, "datetime", fake_dt)
        mp.setattr(C, "time", types.SimpleNamespace(sleep=lambda s: None, time=lambda: 0))
        mp.setattr(C, "subprocess", types.SimpleNamespace(run=self._subprocess_run))
        mp.setattr(C, "ROOT", self.root)
        mp.setattr(C, "STATE", os.path.join(self.root, "data", "state.json"))
        mp.setattr(C, "NOW", iso(self.now))
        mp.setattr(C, "SITE_DIRTY", {"on": False})
        mp.setattr(C, "read_telegram", lambda st: [w.inbox.pop(0) for _ in list(w.inbox)])
        mp.setattr(notify, "telegram", self._telegram)
        mp.setattr(variety, "LEDGER", os.path.join(self.root, "data", "videos.json"))
        mp.setattr(shorts_queue, "ROOT", self.root)
        mp.setattr(shorts_queue, "Q", os.path.join(self.root, "data", "shorts_queue.json"))
        mp.setattr(strategist, "ROOT", self.root)
        mp.setattr(strategist, "PLAYBOOK", os.path.join(self.root, "data", "playbook.json"))
        mp.setattr(writer, "ROOT", self.root)
        mp.setattr(storyboard, "check", lambda sb, repo=None, draft=False: list(w.scenario.problems))
        mp.setattr(writer, "fact_gate", lambda sb, research: [])
        mp.setattr(writer, "revise", lambda slug, notes: (["A01"], []))
        for k in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "ZAPIER_MCP_URL", "ZAPIER_MCP_TOKEN", "GH_TOKEN",
                  "YT_REFRESH_TOKEN"):
            mp.delenv(k, raising=False)
        mp.setenv("YT_READY", "1")

    def _telegram(self, text, button=None, **kw):
        self.sent.append((self.now, text, C.ANSWERING["on"]))
        return True

    def _subprocess_run(self, cmd, cwd=None, capture_output=False, text=False, **kw):
        if cmd[0] == "gh":
            try:
                return _sp.CompletedProcess(cmd, 0, self.gh(cmd[1:]), "")
            except KeyError as e:
                return _sp.CompletedProcess(cmd, 1, "", f"not found: {e}")
        if cmd[0] == "git" and self.real_git:
            return _sp.run(cmd, cwd=cwd, capture_output=capture_output, text=text, **kw)
        if cmd[0] == "git":
            a = cmd[1:]
            rc, out = 0, ""
            if a[:2] == ["diff", "--cached"]:
                rc = 1  # there is always something to commit
            elif a[0] == "commit":
                self.commits.append(a[-1])
            elif a[:2] == ["pull", "--rebase"] and self.pull_conflicts:
                self.pull_conflicts -= 1
                rc = 1
            elif a[0] == "push" and self.push_rejects:
                self.push_rejects -= 1
                rc = 1
            return _sp.CompletedProcess(cmd, rc, out, "")
        raise AssertionError(f"sandbox: unexpected command {cmd}")

    # ------------------------------------------------------------ fake GitHub (gh)
    def gh(self, a):
        a = list(a)
        if a[:2] == ["run", "list"]:
            wf = a[a.index("--workflow") + 1]
            runs = sorted((r for r in self.runs.values() if r.workflow == wf and r.visible), key=lambda r: -r.id)[:10]
            return json.dumps([{"databaseId": r.id, "createdAt": iso(r.created), "event": "workflow_dispatch"}
                               for r in runs])
        if a[:2] == ["workflow", "run"]:
            self._start(a[2])
            return ""
        if a[:2] == ["run", "view"]:
            r = self.runs[int(a[2])]
            return json.dumps({"status": r.status, "conclusion": r.conclusion})
        if a[:2] == ["run", "cancel"]:
            r = self.runs[int(a[2])]
            if r.status != "completed":
                r.status, r.conclusion = "completed", "cancelled"
                self.cancelled.append((self.now, r))
            return ""
        if a[:2] == ["release", "list"]:
            return json.dumps([{"tagName": t, "createdAt": iso(c)} for t, c, _ in self.releases])
        if a[:2] == ["release", "download"]:
            tag, d = a[2], a[a.index("-D") + 1]
            data = next(z for t, _, z in self.releases if t == tag)
            os.makedirs(d, exist_ok=True)
            open(os.path.join(d, "outputs.zip"), "wb").write(data or b"")
            return ""
        raise KeyError(" ".join(a[:3]))

    def _identify(self, wf):
        lines = lambda p: self.file(p).splitlines()  # noqa: E731
        if wf == "studio_step.yml":
            c = json.loads(lines("ops/STEP")[0])
            script, args = c[0], c[1:]
            if script == "research.py":
                return ("topics", None) if args[0] == "topics" else ("research", args[3])
            if script == "screenwriter.py":
                return ("judge" if "--judge-only" in args else "write"), args[0]
            if script == "doc_write.py":
                return "doc_write", args[0]
            if script == "longform.py":
                return "write", args[0]
            if script == "thumb_plan.py":
                return "thumb_plan", args[0]
            if script == "remake.py":
                return "remake", args[0]
            return "tools", None
        if wf == "kaggle_run.yml":
            job, slug = lines("kaggle/RUN")[:2]
            if job == "brain" and lines("kaggle/RUN")[2:3] == ["write"]:
                return "doc_draft", slug
            return {"write": "draft", "cast": "cast", "thumb": "thumb_paint", "inspect": "inspect", "doc": "doc_paint", "brain": "doc_watch"}.get(job, "paint"), slug
        f = {"film_pick.yml": "episodes/PICK", "film_cut.yml": "episodes/CUT", "thumb_make.yml": "episodes/THUMB",
             "film_upload.yml": "episodes/UPLOAD", "shorts_peak.yml": "ops/PEAK",
             "doc_prepare.yml": "episodes/DOC", "doc_cut.yml": "episodes/DOCCUT", "reel.yml": "episodes/REEL"}.get(wf)
        step = {"film_pick.yml": "pick", "film_cut.yml": "cut", "thumb_make.yml": "thumb_make",
                "film_upload.yml": "upload", "shorts_peak.yml": "clip", "doc_prepare.yml": "doc_prepare",
                "doc_cut.yml": "doc_cut", "reel.yml": "doc_cut"}.get(wf, wf)
        return step, (lines(f)[0] if f else None)

    def _start(self, wf):
        step, slug = self._identify(wf)
        self.dispatches[wf] = self.dispatches.get(wf, 0) + 1
        n = self.attempts[(slug, step)] = self.attempts.get((slug, step), 0) + 1
        outcome = self.scenario.outcome(step, n) if slug or step == "topics" else "success"
        mins = self.scenario.minutes.get(step, 60)
        up = os.path.join(self.root, "episodes", slug or "-", "upload.json")
        r = Run(id=1000 + len(self.runs), workflow=wf, step=step, slug=slug, created=self.now,
                end=None if outcome == "hang" else self.now + _dt.timedelta(minutes=mins), outcome=outcome,
                visible=self.dispatches[wf] not in self.scenario.hide.get(wf, ()),
                had_upload=os.path.exists(up) and bool(json.load(open(up)).get("film_id")))
        self.runs[r.id] = r
        self.log.append((self.now, "dispatch", step, slug, outcome, r.visible))

    def runs_of(self, step, slug=None):
        return [r for r in self.runs.values() if r.step == step and (slug is None or r.slug == slug)]

    # ------------------------------------------------------------ what finished runs leave behind
    def _release(self, prefix, zipdata=None, r_style=False):
        tag = f"{prefix}-{'r' if r_style else ''}{len(self.releases) + 1}"
        self.releases.append((tag, self.now, zipdata))
        return tag

    def _finish_runs(self):
        for r in sorted(self.runs.values(), key=lambda r: r.id):
            if r.status == "completed" or r.end is None or r.end > self.now:
                continue
            r.status = "completed"
            if r.outcome in ("fail", "quota"):
                r.conclusion = "failure"
                if r.outcome == "quota":
                    self.file("data/ai_exhausted.json", {"at": iso(self.now), "tried": ["fake: HTTP 429"]})
                continue
            if r.outcome == "fail_after_upload":
                r.conclusion = "failure"
                self._outputs(r, "success")
                continue
            r.conclusion = "success"
            self._outputs(r, r.outcome)

    def _outputs(self, r, how):
        s, ep = r.slug, f"episodes/{r.slug}"
        bad = how == "crash"
        if r.step == "research":
            self.file(f"{ep}/research.json", "{broken" if bad else {"version": 2, "gaps": self.gaps.get(s, []), "claims": self.claims.get(s, [])})
        elif r.step == "draft":
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as z:
                if how != "partial":
                    z.writestr("out/storyboard.json", json.dumps(STORYBOARD))
                    z.writestr("out/writer_log.json", json.dumps({"problems": []}))
                z.writestr("out/writer_progress.json", json.dumps({"chapters": {"0": {"score": 8}}}))
            self._release(f"kaggle-write-{s}", b"not a zip" if bad else buf.getvalue())
        elif r.step == "remake":
            self.file(f"{ep}/remake.json", "{broken" if bad else {"parts": ["thumb"], "note": "x"})
        elif r.step == "judge":
            self.file(f"{ep}/writer_log.json", "{broken" if bad else {"problems": []})
        elif r.step == "paint":
            self._release(f"kaggle-film-{s}")
        elif r.step == "pick":
            p = os.path.join(self.root, ep, "pick_report.md")
            if bad:
                if os.path.exists(p):
                    os.remove(p)
            else:
                self.file(f"{ep}/pick_report.md", "Redo: none\nRevoice: none\n")
        elif r.step == "cut":
            self._release(f"film-{s}", r_style=True)
        elif r.step == "thumb_paint":
            self._release(f"kaggle-thumb-{s}")
        elif r.step == "thumb_make":
            self._release(f"thumbs-{s}")
            p = os.path.join(self.root, ep, "thumb_choice.json")
            if bad:
                if os.path.exists(p):
                    os.remove(p)
            else:
                self.file(f"{ep}/thumb_choice.json", THUMB_CHOICE)
        elif r.step == "inspect":
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as z:
                if not bad:
                    z.writestr("out/inspection.json", json.dumps(self.inspection))
            self._release(f"kaggle-inspect-{s}", buf.getvalue())
        elif r.step == "upload":
            if not r.had_upload:  # what studio/upload.py does: never twice once upload.json holds the id
                self.youtube_uploads.append((self.now, s))
                n = len(self.youtube_uploads)
                up = {"slug": s, "film_id": f"yt{n}"}
                if self.hour_gap:  # what studio/upload.py does since 25 Dec 2026
                    up["short_upload_after"] = iso(self.now + _dt.timedelta(minutes=75))
                else:
                    up["short_id"] = f"ys{n}"
                self.file(f"{ep}/upload.json", up)
            elif self.hour_gap:
                up = json.loads(self.file(f"{ep}/upload.json"))
                if not up.get("short_id") and iso(self.now) >= up["short_upload_after"]:
                    self.short_uploads.append((self.now, s))
                    up.pop("short_upload_after")
                    up["short_id"] = "ys"
                    self.file(f"{ep}/upload.json", up)
        elif r.step == "doc_write":
            self.file(f"{ep}/storyboard.json", {**STORYBOARD, "style": "documentary"})
            self.file(f"{ep}/doc_log.json", "{broken" if bad else {"problems": self.script_problems.pop(0) if self.script_problems else []})
        elif r.step == "doc_draft":
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as z:
                z.writestr("out/episode/doc_progress.json", json.dumps({"chapters": {}}))
                if how != "partial":
                    z.writestr("out/episode/doc.json", json.dumps({"chapters": [], "short": {}}))
                    z.writestr("out/episode/storyboard.json", json.dumps({**STORYBOARD, "style": "documentary"}))
                    z.writestr("out/episode/doc_log.json", json.dumps({"problems": []}))
            self._release(f"kaggle-brain-{s}", b"not a zip" if bad else buf.getvalue())
        elif r.step == "doc_prepare":
            if not bad:
                job = {"id": "s1", "type": "scene", "prompt": "a desk", "tall": False, "seed": 0}
                self.file(f"{ep}/jobs.json", {"jobs": [job]})
                self.file(f"{ep}/cut.json", {"film": {"shots": [{"job": "s1"}]}, "short": {"shots": [], "total": self.short_s.pop(0) if self.short_s else 40}, "thumbs": []})
        elif r.step == "doc_paint":
            self._release(f"kaggle-doc-{s}")
        elif r.step == "doc_watch":
            self._release(f"kaggle-brain-{s}")
        elif r.step == "doc_cut":
            self._release(f"film-{s}")
            self._release(f"thumbs-{s}")
            self.file(f"{ep}/thumb_choice.json", THUMB_CHOICE)
            self.file(f"{ep}/doc_report.json", "{broken" if bad else (self.reports.pop(0) if self.reports else {"gate": [], "notes": [], "redo": []}))
        elif r.step == "topics":
            self.topic_n += 1
            k = "".join("abcdefghij"[int(c)] for c in str(self.topic_n))  # (the conductor compares letters only)
            self.file("data/topics.json", {"made": self.now.date().isoformat(), "topics": [
                {"name": f"Founder {k.title()}", "product": f"App {k}", "hook": "a true story"}]})

    # ------------------------------------------------------------ the driver
    def round(self):
        self._finish_runs()
        for slug, v in self.state().get("videos", {}).items():
            key = (slug, v.get("since"))
            if v.get("step") == "film_review" and key not in self.answered:
                self.answered.add(key)
                self.inbox.extend(self.scenario.owner(self, slug, v))
        if self.scenario.on_round:
            self.scenario.on_round(self)
        C.NOW = iso(self.now)
        C.main()
        self.now += self.step

    def simulate(self, rounds, scenario=None, until=None):
        """Run up to `rounds` conductor rounds (each `self.step` of simulated time); stop early when until(world)."""
        if scenario is not None:
            self.scenario = scenario
        for i in range(rounds):
            self.round()
            if until and until(self):
                return i + 1
        return rounds

    # ------------------------------------------------------------ helpers for tests
    def steps_of(self, slug):
        """The steps the video went through (its history, without repeats in a row)."""
        out = []
        for h in self.video(slug).get("history", []):
            s = h.split()[-1]
            if not out or out[-1] != s:
                out.append(s)
        return out

    def owner_messages(self, answering=None):
        return [t for _, t, a in self.sent if answering is None or a == answering]


class GitWorld(FakeWorld):
    """The fake world on a REAL git repo: ROOT is a clone of a temp bare 'GitHub' repo, and `other` is a second
    clone standing for the studio's other workflows, which push at the same time as the conductor."""

    def __init__(self, tmp, monkeypatch, scenario=None, step=_dt.timedelta(minutes=30)):
        tmp = str(tmp)
        for k, v in {"GIT_AUTHOR_NAME": "sandbox", "GIT_AUTHOR_EMAIL": "s@x", "GIT_COMMITTER_NAME": "sandbox",
                     "GIT_COMMITTER_EMAIL": "s@x", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}.items():
            monkeypatch.setenv(k, v)
        self.remote, seed, self.other = (os.path.join(tmp, n) for n in ("remote.git", "seed", "other"))
        git = lambda *a, cwd=tmp: _sp.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True)  # noqa
        git("init", "-q", "--bare", "-b", "main", self.remote)
        git("init", "-q", "-b", "main", seed)
        FakeWorld.populate(seed)
        git("add", "-A", cwd=seed)
        git("commit", "-qm", "seed", cwd=seed)
        git("push", "-q", self.remote, "main", cwd=seed)
        root = os.path.join(tmp, "repo")
        git("clone", "-q", self.remote, root)
        git("clone", "-q", self.remote, self.other)
        self._g = git
        super().__init__(root, monkeypatch, scenario, real_git=True, step=step)

    def other_push(self, files=None, delete=(), msg="another workflow"):
        """Another workflow commits and pushes (after pulling): files {path: text}, delete [paths]."""
        o = self.other
        self._g("pull", "-q", "--rebase", cwd=o)
        for p, text in (files or {}).items():
            full = os.path.join(o, p)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            open(full, "w").write(text)
        for p in delete:
            self._g("rm", "-q", p, cwd=o)
        self._g("add", "-A", cwd=o)
        self._g("commit", "-qm", msg, cwd=o)
        self._g("push", "-q", cwd=o)

    def remote_file(self, path):
        r = _sp.run(["git", "--git-dir", self.remote, "show", f"main:{path}"], capture_output=True, text=True)
        return r.stdout if r.returncode == 0 else None

    def unpushed(self):
        return _sp.run(["git", "log", "--oneline", "@{u}..HEAD"], cwd=self.root, capture_output=True,
                       text=True).stdout.strip()


def simulate(world, rounds, scenario=None, until=None):
    return world.simulate(rounds, scenario, until)


def step_is(slug, *steps):
    return lambda w: (w.video(slug) or {}).get("step") in steps
