# The sandbox: the conductor in a fake world

`python -m pytest -q tests/sandbox` runs the **real** `studio/conductor.py` (`main()`, round after round) through
whole video lifecycles, with GitHub, Kaggle, Telegram, YouTube/Zapier, git and the clock faked. It needs no network
and no secrets, and it takes a few seconds. Run it before you change the conductor, `upload.py`, or the steps'
outputs.

- `fakeworld.py` has the fake world (`FakeWorld`, `GitWorld`) and the `Scenario` that says what the outside world does.
- `conftest.py` blocks all network access and gives the tests the `world` / `make_world` fixtures.
- `test_sandbox_*.py` hold the invariants: the lifecycle and failures, owner commands and ops requests, upload
  idempotency, and git push conflicts.

## How it works
Each `world.round()`:
1. finishes the fake runs whose time is up. A finished run writes what the real step would write: `research.json`
   v2, the Kaggle draft `outputs.zip` as a `kaggle-write-*` release, `writer_log.json`, `pick_report.md`, the
   `film-*` / `thumbs-*` / `kaggle-*` releases, `thumb_choice.json`, `upload.json` and `data/topics.json`;
2. puts the owner's answer into the Telegram inbox when a video waits in `film_review`;
3. sets `conductor.NOW`, then calls `conductor.main()`;
4. moves the simulated clock on by `world.step` (30 minutes by default).

`world.simulate(rounds, scenario, until=...)` repeats this. Useful things to check afterwards:
- `world.video(slug)`: the video's entry in the saved state;
- `world.steps_of(slug)`: the steps it went through;
- `world.runs_of(step, slug)`: every run that was dispatched;
- `world.youtube_uploads`: real uploads, so you can catch doubles;
- `world.sent`: what reached the owner on Telegram;
- `world.cancelled` and `world.log`.

## Adding a scenario
Most new cases are one `Scenario(...)`:

```python
def test_paint_fails_twice_then_works(world):
    world.inbox.append("/make Tony Dinh | TypingMind")          # the owner starts a film
    sc = Scenario(plan={"paint": ["fail", "fail"]})             # attempts 1 and 2 fail, then success
    world.simulate(400, sc, until=step_is("typingmind", "done", "stopped"))
    assert world.video("typingmind")["step"] == "done"
```

- `plan={step: "fail"}` applies to every attempt; a list applies to attempts 1, 2, … in order. The outcomes are:
  - `success`;
  - `fail` (this also stands for a Kaggle ERROR);
  - `quota` (the run fails and `data/ai_exhausted.json` is written, as for a 429);
  - `hang`;
  - `crash` (the output breaks the completion handler);
  - `partial` (a Kaggle draft with no storyboard);
  - `fail_after_upload`.

  Steps are named as the conductor names them: `research draft judge paint pick cut thumb_plan thumb_paint
  thumb_make upload topics`.
- `hide={"film_pick.yml": [2, 3]}`: that workflow's 2nd and 3rd dispatched runs start, but never show up in
  `gh run list`, so `dispatch()` raises.
- `minutes={"paint": 600}` sets how long that step's runs take.
- `owner=lambda world, slug, v: ["/change @%s shorter ending" % slug]` sets the owner's answer at `film_review`. Use
  `[]` for an owner who doesn't reply.
- `problems=[...]` is what the script checker reports.
- `on_round=hook(world)` runs before every round. For example, `GitWorld.other_push(...)` there stands for another
  workflow pushing.
- `world.push_rejects = n` / `world.pull_conflicts = n` make the fake git reject pushes or rebases.
- `GitWorld(tmp_path, monkeypatch)` uses a real temp git repo with a bare "GitHub" remote.
- Fixture files go in with `world.file(path, data)`. Requests to the conductor go in as
  `world.file("ops/ADD_VIDEOS.json", [...])`.

If the conductor gets a new outside touch point (a new `gh` command, a new workflow, a new output file), teach
`FakeWorld.gh`, `_identify` and `_outputs` about it. Unknown `gh` commands fail loudly, and so does any other
subprocess or network call.

## Found a bug?
Don't weaken the test. Mark it `@pytest.mark.xfail(strict=True, reason="BUG: ...")` and fix the production code. Once
the fix is in, the test passes, strict xfail turns that into a failure, and you remove the marker.

## Not simulated
- What the steps do inside (AI calls, Kaggle notebooks, ffmpeg). Only their outputs are faked.
- The casting and tool-Short paths, the after-release `clip` step, and `loop()` (duty mode).
- `/tmp/draft_dl` and `/tmp/cast_dl` are real temp paths, because the conductor hard-codes them.
