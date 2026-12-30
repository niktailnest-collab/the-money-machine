# System map: what every part does, in order

The whole studio on one page (updated 21 Dec 2026). Everything runs on free services (GitHub Actions, Kaggle,
free AI APIs, Zapier, Telegram) with nobody watching. The owner only approves finished films.


## Documentary films (the look of new films since 25 Dec 2026)
`data/settings.json` `"look": "documentary"`; a film keeps the look it started with. The rest of this page describes the cartoon route, which
still works. Research, approval, upload, website and the weekly learners are shared.

| Step | What happens | Where | Runs on |
|---|---|---|---|
| `research` | facts with sources; a story without enough evidence is replaced by the next one **the same day** (up to 5 a day) | `research.py`, conductor `next_story` | GitHub |
| `doc_write` | outline, chapters, a second AI judges, weak chapters again, Short, title, thumbnails. No number without a source, no page that isn't in the research | `doc_write.py`, `doc.py` (format and checks), `examples/doc_example.json` | GitHub (free AIs) |
| (same step) `studio/board.py` | the art director: painted pictures ordered line by line for the film, for its Short and for three thumbnails, all in one look taken from this story; kept in `episodes/<slug>/board.json`, painted in `doc_paint`, cut in by `reel/direct.py`. If the free AIs are used up it waits up to three days, then the film goes on without |
| `doc_prepare` | the narrator (Gemini TTS, 10 free requests a day, takes kept in `docassets-*` releases), real pages photographed, every shot timed to the words | `doc_voice.py`, `doc_capture.js`, `doc_plan.py`, `doc_prepare.yml` | GitHub |
| `doc_paint` | AI scenes checked by a vision AI, the desk room in 3D, a few scenes that really move, the score. Nothing is made twice | `kaggle/doc/run.py`, `identity/desk.py` | Kaggle GPU (6-10 h) |
| `doc_cut` | light balanced between neighbours, edit, sound, gate, reviewer model, Short, thumbnails, description | `doc_cut.py`, `identity/{finish,edit,gate,critic}.py`, `doc_cut.yml` | GitHub |
| repair | scenes the reviewer or the checker rejects are painted again once, then cut again | conductor `doc_done` | both |
| `upload` -> `short_wait` -> `short_upload` | the film first; its Short in its own run at least an hour later, scheduled for the next day | `upload.py`, conductor | GitHub |

To start a step by hand: `ops/ADD_VIDEOS.json` with `[{"restart": "<slug>", "step": "doc_cut"}]` (any step above).

## What the channel posts (owner, 15 Dec 2026)

| Type | Per month | Made by |
|---|---|---|
| Long film: a real person's present-era AI journey, exactly how they did it | at least 4 a month, one after another | `screenwriter.py` + the film pipeline |
| The film's Short (one per film, its OWN script for people who never saw the film, public a day after it) | one per film | `short_plan.py write_story` → `trailer.py build_story` (a clip cut from the film only if it can't be drawn) |
| Extra clips cut from a film (old films only; off for drawn films: a clip doesn't make sense without the film) | 0 | `shorts_plan.py` |
| AI-tool Shorts | paused (`data/settings.json` `tool_shorts`) | `tool_shorts.py` |

## The look (owner, 18 Dec 2026)
Cartoon films: characters are **drawn in code** (cut-out style, clean outlines, one cel shadow), each designed once and
kept the same in every scene, acting on **AI-painted empty sets**. Why: painted people all looked alike, barely moved
and reused pictures where they didn't fit. Scenes come from the screenwriter's layout (`screenwriter.py`
`layout_cartoon`: set, who stands where, gestures, faces, inserts); the vocabulary is in `engine/cartoon_spec.py`.
Original characters only (no famous look-alikes), no real logos, dramatisation labelled.

## A film, step by step (the conductor runs every step by itself)

| Step | What happens | Code | Runs on |
|---|---|---|---|
| Story | Daily, when a film is due: finds well-documented people (+ trending subjects) and picks the first one the people registry allows (never published / in progress / refused; stopped ones after a cool-down) | `research.py topics`, `people.py` | GitHub |
| Research | The person's own words first; a fact is kept only if its quote is on the page and its figures are in the quote; coverage gaps are filled once, or the story is skipped | `research.py dossier` | GitHub |
| Script | Spine → chapters on Kaggle's GPU (our own Gemma 4 31B), then judged online (8-dimension rubric, pass ≥7.5, fact-aware); failing chapters rewritten up to 3 times | `screenwriter.py`, `kaggle/write` | Kaggle + GitHub |
| Cast | New characters get a voice chosen automatically; their cartoon look is designed in code so no two look alike (real people keep theirs in `data/design_bank.json`, saved under their full name) | `kaggle/cast`, `designer.py`, conductor `auto_cast` | Kaggle + GitHub |
| Paint + voices + music | Z-Image Turbo paints each **empty set** (a place with nobody in it, ~15-20 per film); Chatterbox voices checked by Whisper; ACE-Step music; Real-ESRGAN upscale | `kaggle/film` | Kaggle GPU |
| Pick | Best take per set (open vision model on the GPU; a set with any person in it, even on a poster, is rejected); rejected sets repainted once; badly heard lines re-recorded once | `picker.py`, `film_pick.yml` | Kaggle + GitHub |
| Cut | 6 machines draw a stretch each at once (finished parts are kept, so a retry redraws only failed parts), then one joins them. **Drawn characters act on the painted sets** (`engine/puppet.py` characters, `engine/cartoon.py` scenes; sized to the room, shaded by the set's light, one glow/vignette finish per frame, nobody drawn on top of anyone; Leo from `data/companion.json` is the regular friend): gestures, faces, blinks, lip sync (Rhubarb), walking in, an automatic camera (wide, close-ups on whoever speaks, two-shots), full-screen inserts (a number, a date, a phone). Captions with the speaker's name, music, mix; quality check (length, sync, loudness, black frames); **film check** (drawn films: only problems in the painted set - text, logos, a painted person - send a set back for repainting); the Short drawn **upright** from its own script (lines S01..., voiced with the film), following whoever speaks (if it can't be drawn, a trailer is cut from the film instead; `short_source.txt` in the release says which, and the upload titles it by it); description | `film.py`, `engine/cartoon.py`, `film_qa.py`, `trailer.py`, `describe.py` | GitHub |
| Final check | A Kaggle GPU vision AI looks at a moment from every scene, the Short and the thumbnails (people in sets, gibberish, logos, blank frames, faces cut off or covered, captions, words over faces); repaints / re-cuts / remakes thumbnails once by itself; anything left is told to the owner in plain words; never holds a film back | `inspector.py`, `kaggle/inspect` | Kaggle GPU |
| Thumbnails | 3 options from the film's own sets with the characters drawn big (the emotion and pose of each concept), fact-checked words, AI pick | `thumb_plan.py`, `thumbnail.py` | GitHub |
| **Owner** | Telegram link → website: watch, pick a thumbnail, Approve / Make it again / No. `/change` notes on a drawn film can change lines, sets (kept empty) and how the characters act (faces, gestures: a new cut only) | `site/`, conductor | phone |
| Upload | Film + its Short to the Money & Machines channel over our own YouTube connection (Zapier only as the spare route), with the synthetic-content label; never twice. Films go public when approved (at least 2 days apart; otherwise YouTube's scheduled publishing at 14:00 UTC), each film's Short 24 h after its film (`upload.publish_plan`). An upload try that ended without an id is looked
for on the channel (`youtube.find_upload`) before anything is uploaded again | `upload.py`, `youtube.py`, `zapier.py` (spare) | GitHub |

## How it improves itself
- **Weekly - own results** (`analytics.py`): views, retention, click-through → lessons for scripts and thumbnails,
  format scores (`variety.py`).
- **Weekly - the strategist** (`strategist.py`, `kaggle/study`, `watcher.py`): studies the niche's best recent videos
  and Shorts (outliers: many views for their channel's size) and our own - their words (Kaggle) and their picture and
  sound (Gemini watches them; a busy service is retried later in the run) - and keeps a playbook
  (`data/playbook.json`) of trial rules, kept only once a video that used them has enough views, or dropped. The
  film's plan and every chapter, titles, thumbnails, the Short's script, voice energy and the camera/sound/graphics
  settings (`engine/style.py`, frozen into each storyboard) follow it.
- **Weekly - trends** (`trends.py`, Mondays): who and what is rising on similar channels → a new story brief and
  search terms (who we look for is never fixed), title/hook notes for the writer, Shorts openings for the Short
  writer, thumbnail notes.
- **Daily - title and thumbnail tests** (`abtest.py`, `reach.py`): the winner stays; each result is a lesson (what
  won, in words) for the next titles and thumbnails.
- Every loop, end to end, with its test: `docs/SELF_IMPROVEMENT.md` and `tests/test_learning_loops.py`.
- **Weekly - rules** (`policy_watch.py`): YouTube's monetization / AI-content pages; the owner hears of changes.

- **Daily - the builder** (`builder.py`): ideas the engine can't do yet become new files in the workshop
  (`engine/extras/`: graphics, gestures, effects, sounds, props, transitions; toolbox `kit.py`), kept only when
  safe, checked in code (stays in its box, no flashing over 3 a second, transitions cover the cut), tested and
  approved by a vision check. Up to 3 a day. The writers see everything in the workshop (`extras.describe()`).

## How it stays healthy for years (21 Dec 2026, `docs/FUTURE_PROOFING.md`)
- **People registry** (`people.py`, `data/people.json`): everyone told, being made, refused or stopped; forgiving
  name/product matching; kept by the conductor every round; read by the story search, the pick and `/make`.
- **Not the same words twice** (`variety.recent_films`): recent titles, Short hooks, thumbnail words and places go to
  the plan writer and the thumbnail planner; a title too close to a recent one is sent back.
- **Housekeeping, daily** (`cleanup.py`, `housekeeping.yml`): old releases nobody needs deleted (logged), growing
  files trimmed; the conductor archives month-old finished videos to `data/archive/`.
- **Rulebook** (`rulebook.py`, called by the strategist): ≤4 active rules per area, no repeats / contradictions /
  dropped rules back, kept rules re-tested after 120 days, old ones compacted.
- **Shared files merge by key** (`jsonmerge.py`, `.gitattributes`): two workflows changing `data/*.json` both keep
  their changes.
- **Allowances** (`budget.py`, `data/usage.json`): Zapier tasks and YouTube API units counted; non-urgent calls wait
  for the upload reserve.
- **Watchdog, daily** (`watchdog.py`): every loop's last success, stuck films/uploads, disabled workflows, the
  YouTube key (one message with exact steps), the $0 rule; one Telegram message when something changes, weekly
  reminder at most.
- **Secrets** (`secrets_scan.py`): tests fail on a committed key; messages and logs are redacted.
- **/takedown** (`takedown.py`): a person's videos made private on YouTube, waiting Shorts cancelled, never again.

## How it repairs itself
- Retries (0/30/90 min, then daily); stuck runs cancelled; a video failing for 3 days is dropped (uploads never).
- **The doctor** (`doctor.py`, rules in `docs/DOCTOR_RULES.md`): when a step fails twice or a scheduled job fails,
  it classifies the failure and, for a confident code/config bug, commits the smallest fix that passes all tests
  (sandbox included). Max 2 a day; reverted automatically if it didn't help.
- Details and diagnostic switches: `docs/TROUBLESHOOTING.md`.

## What the owner hears (Telegram)
Daily update · a link when a film is ready · weekly report · weekly strategy notes · weekly trends · policy changes ·
rare problems. Guide: `docs/OWNER_GUIDE.md`.

## Where things live
- `studio/`: all the logic. `engine/`: drawing, sound and lip-sync helpers used by the cutter.
- `kaggle/<job>/run.py`: GPU/CPU jobs (write, cast, film, thumb, study), started through `kaggle/RUN`.
- `.github/workflows/`: one workflow per step; `conductor_duty.yml` is the always-on conductor.
- `episodes/<slug>/`: one folder per film. `data/`: the channel's memory (state, ledger, playbook, trends,
  lessons, policies, doctor log). `ops/`: switches for a developer (see TROUBLESHOOTING).
- `tests/`: unit tests and `tests/sandbox/` (whole-lifecycle simulations with failures injected).
- `archive/`: early experiments, not used by anything live.

## The studio website
`site/index.html` on GitHub Pages (`site.yml`, built by `site_build.py`):
https://niktailnest-collab.github.io/the-money-machine/ - live status and review. Buttons send commands through
`t.me/<bot>?start=…` (always naming the video with `@slug`); only the owner's chat is obeyed.
