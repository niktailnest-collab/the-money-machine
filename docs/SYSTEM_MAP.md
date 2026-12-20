# System map: what every part does, in order

The whole studio on one page (updated 16 Dec 2026). Everything runs on free services (GitHub Actions, Kaggle,
free AI APIs, Zapier, Telegram) with nobody watching. The owner only approves finished films.

## What the channel posts (owner, 15 Dec 2026)

| Type | Per month | Made by |
|---|---|---|
| Long film: a real person's present-era AI journey, exactly how they did it | at least 4 a month, one after another | `screenwriter.py` + the film pipeline |
| Trailer Short (one per film, uploaded with it) | 2 | `trailer.py` |
| Best-moment Short (at most 1 per film, only if viewer retention shows a truly best moment) | 0–2 | `shorts_plan.py peak` |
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
| Story | Daily, when a film is due: finds well-documented people (+ trending subjects) and picks the first untried | `research.py topics` | GitHub |
| Research | The person's own words first; a fact is kept only if its quote is on the page and its figures are in the quote; coverage gaps are filled once, or the story is skipped | `research.py dossier` | GitHub |
| Script | Spine → chapters on Kaggle's GPU (our own Gemma 4 31B), then judged online (8-dimension rubric, pass ≥7.5, fact-aware); failing chapters rewritten up to 3 times | `screenwriter.py`, `kaggle/write` | Kaggle + GitHub |
| Cast | New characters get a voice chosen automatically; their cartoon look is designed in code so no two look alike (real people keep theirs in `design_bank.json`) | `kaggle/cast`, `designer.py`, conductor `auto_cast` | Kaggle + GitHub |
| Paint + voices + music | Z-Image Turbo paints each **empty set** (a place with nobody in it, ~15-20 per film); Chatterbox voices checked by Whisper; ACE-Step music; Real-ESRGAN upscale | `kaggle/film` | Kaggle GPU |
| Pick | Best take per set (open vision model on the GPU; a set with any person in it, even on a poster, is rejected); rejected sets repainted once; badly heard lines re-recorded once | `picker.py`, `film_pick.yml` | Kaggle + GitHub |
| Cut | 6 machines draw a stretch each at once (finished parts are kept, so a retry redraws only failed parts), then one joins them. **Drawn characters act on the painted sets** (`engine/puppet.py` characters, `engine/cartoon.py` scenes): gestures, faces, blinks, lip sync (Rhubarb), walking in, an automatic camera (wide, close-ups on whoever speaks, two-shots), full-screen inserts (a number, a date, a phone). Captions with the speaker's name, music, mix; quality check (length, sync, loudness, black frames); **film check** (drawn films: only problems in the painted set - text, logos, a painted person - send a set back for repainting); trailer drawn **upright** for Shorts, following whoever speaks (later Shorts jobs fetch the sets with `.github/cartoon_sets.sh`; without them the film's picture is cropped); description | `film.py`, `engine/cartoon.py`, `film_qa.py`, `trailer.py`, `describe.py` | GitHub |
| Final check | A Kaggle GPU vision AI looks at a moment from every scene, the Short and the thumbnails (people in sets, gibberish, logos, blank frames, faces cut off or covered, captions, words over faces); repaints / re-cuts / remakes thumbnails once by itself; anything left is told to the owner in plain words; never holds a film back | `inspector.py`, `kaggle/inspect` | Kaggle GPU |
| Thumbnails | 3 options from the film's own sets with the characters drawn big (the emotion and pose of each concept), fact-checked words, AI pick | `thumb_plan.py`, `thumbnail.py` | GitHub |
| **Owner** | Telegram link → website: watch, pick a thumbnail, Approve / Make it again / No. `/change` notes on a drawn film can change lines, sets (kept empty) and how the characters act (faces, gestures: a new cut only) | `site/`, conductor | phone |
| Upload | Film + trailer through Zapier to the Money & Machines channel, with the synthetic-content label; never twice. Films go public when approved (2 days apart at most; otherwise YouTube's scheduled publishing at 14:00 UTC), each trailer Short 24 h after its film (`upload.publish_plan`) | `upload.py`, `zapier.py` | GitHub |

## How it improves itself
- **Weekly - own results** (`analytics.py`): views, retention, click-through → lessons for scripts and thumbnails,
  format scores (`variety.py`).
- **Weekly - the strategist** (`strategist.py`, `kaggle/study`): studies the niche's best recent videos and our own
  (openings, pace, explanation, titles, thumbnails) and keeps a playbook (`data/playbook.json`) of trial rules that
  are kept or dropped by our results. Writer, titles, thumbnails and voice energy follow it.
- **Monthly - trends** (`trends.py`): who and what is getting attention on similar channels → story picks.
- **Weekly - rules** (`policy_watch.py`): YouTube's monetization / AI-content pages; the owner hears of changes.

- **Daily - the builder** (`builder.py`): ideas the engine can't do yet become new files in the workshop
  (`engine/extras/`: graphics, gestures, effects, sounds, props, transitions; toolbox `kit.py`), kept only when
  safe, checked in code (stays in its box, no flashing over 3 a second, transitions cover the cut), tested and
  approved by a vision check. Up to 3 a day. The writers see everything in the workshop (`extras.describe()`).

## How it repairs itself
- Retries (0/30/90 min, then daily); stuck runs cancelled; a video failing for 3 days is dropped (uploads never).
- **The doctor** (`doctor.py`, rules in `docs/DOCTOR_RULES.md`): when a step fails twice or a scheduled job fails,
  it classifies the failure and, for a confident code/config bug, commits the smallest fix that passes all tests
  (sandbox included). Max 2 a day; reverted automatically if it didn't help.
- Details and diagnostic switches: `docs/TROUBLESHOOTING.md`.

## What the owner hears (Telegram)
Daily update · a link when a film is ready · weekly report · weekly strategy notes · monthly trends · policy changes ·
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
