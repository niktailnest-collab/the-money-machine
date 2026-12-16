# System map: what every part does, in order

This is the whole studio on one page. Everything runs on free services and is driven from Telegram.

## What the channel posts (owner decision D2, updated 13 Dec 2026)

| Type | Per month | Made by |
|---|---|---|
| Long video, 12–16 min: a real person's full journey and exactly how they did it | 2 | `studio/screenwriter.py` |
| Trailer Short (one per long video, uploaded with it) | 2 | `studio/trailer.py` |
| Cut-down Short (at most 1 per long video, only if it scores 8/10+) | 0–2 | `studio/shorts_plan.py` + `trailer.py` |
| AI-tool Shorts (about 45 s, presented by Mai, official app material when allowed) | about 8 | `studio/tool_shorts.py` + `press_kit.py` |

Shorts go out 3 days a week (Mon, Wed, Fri) from the Shorts calendar (`studio/shorts_queue.py`).

## Long video, step by step (the conductor runs this; you answer on Telegram)

| Step | What happens | Code | Runs on |
|---|---|---|---|
| Topic | Finds well-documented people who explained how they did it; you pick one with `/pick N`, or name one with `/make Name \| Product` | `research.py topics` | GitHub |
| Research | Reads about 30 pages. A fact is kept only if its exact quote is on the page. Sources are rated; process facts (tools, steps, costs, channels) come first | `research.py dossier` | GitHub |
| Script | Drafted on the free Kaggle GPU by our own writing model, then checked and judged online (videos with older research still use `longform.py`) | `screenwriter.py` + `kaggle/write` | Kaggle GPU + GitHub |
| Your OK | Chapter list plus a link to the full script. `/approve` or `/change …` | conductor | Telegram |
| Casting | New characters: 6 faces and 3 voices each; you choose with `/cast id face voice` | `kaggle/cast` | Kaggle GPU |
| Painting + voices | Z-Image Turbo paints every shot twice (both free GPUs); voices recorded and checked by Whisper | `kaggle/film` + `kaggle/common/painter.py` | Kaggle GPU |
| Picking | The open vision AI on the same GPU rejects broken hands and faces, wrong people, extra people and stray text; one repaint round for rejected shots | `picker.py` + `local_vl.py` | Kaggle GPU |
| Cut | Film with camera moves, lip movement, captions, music and sound; trailer, at most 1 cut-down Short and description | `film.py`, `trailer.py`, `shorts_plan.py`, `describe.py` | GitHub |
| Thumbnails | 3 painted from scratch in different layouts, checked at phone size and against past thumbnails; the AI picks one | `thumb_plan.py`, `kaggle/thumb`, `thumbnail.py` | Kaggle + GitHub |
| Your OK | Film and thumbnail links. `/thumb N`, `/approve` or `/change …` | conductor | Telegram |
| Upload | Film and trailer go up (private until Google's audit); the 3 Shorts join the calendar | `upload.py`, `shorts_queue.py` | GitHub |

## AI-tool Short, step by step
`/tools` → `/toolshort N` → research (verified facts) and press kit (official material, only if the maker's terms
allow media use) → script with an editor pass → your OK → painting + voices → picking → cut → your OK → Shorts
calendar.

## How it improves itself
- **Scripts:** an editor scores every chapter and the whole film; anything under 8/10 is rewritten. Weekly,
  YouTube's drop-off data turns into lessons that every new script must follow (`analytics.py`).
- **Variety:** long-video formats rotate and learn from results (`variety.py`, `formats.json`). Tool-Short
  formats learn from how far people watch. Thumbnail layouts learn from click-through, and clicks that don't stay
  count against them (`thumb_plan.py`).
- **Pictures:** the vision checker rejects bad paintings before they reach a film; your picks and `/change` notes
  rewrite the affected shots.
- **Rules:** every Monday YouTube's policy pages are checked for changes (`policy_watch.py`).

## Where things live
- `studio/`: all the logic (Python). `engine/`: drawing, sound and lip-sync helpers used by the cutter.
- `kaggle/film`, `kaggle/cast`, `kaggle/thumb`, `kaggle/common/painter.py`: GPU jobs.
- `.github/workflows/`: one workflow per step (see the table above). `ops/` and `episodes/*` trigger files start
  them.
- `episodes/<slug>/`: one folder per video (storyboard, research, picks, script, thumbnails, media).
- `data/`: the channel's memory (videos ledger, state, Shorts queue, thumbnail history, lessons, policies).
- `char_bank/`, `voice_bank/`: approved faces and voices. `assets/LICENSES.csv`: licence of everything used.
- `archive/`: the early experiments (kept for reference, not used).

## Your Telegram commands
`/topics` `/pick N` `/make Name | Product` `/approve` `/change …` `/cast id face voice` `/thumb N`
`/tools` `/toolshort N` `/shorts` `/status` `/publish` `/pause` `/resume` `/stop` `/help`

## The studio website
`site/index.html`, published on GitHub Pages by `.github/workflows/site.yml` (built by `studio/site_build.py`):
https://niktailnest-collab.github.io/the-money-machine/
- Live status: the page reads `data/state.json` and `data/shorts_queue.json` from the repository when opened.
- Review: whatever waits for the owner (film, Shorts, thumbnails, cast faces and voices) is copied in small review
  versions at build time; every build replaces the whole site, so nothing is stored for long.
- Buttons open `t.me/<bot>?start=<command in base64url>`; the conductor turns `/start <that>` back into the command
  (`from_site`). Only the owner's chat is obeyed. Every Telegram message has an "Open the studio" button.
- The conductor rebuilds the site whenever a video's step or waiting state changes.

