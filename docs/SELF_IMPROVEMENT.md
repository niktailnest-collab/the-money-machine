# How the channel keeps improving itself (and never repeats itself)

Why: in July 2026 YouTube clarified that "generic, repetitive or template-based" videos, made with AI or templates
with little variation, can't be monetized. Our first two videos used the same formula. This system stops that.

## 1. Every video gets a different recipe
`studio/formats.json` lists 7 format choices, each with several options:
structure, who tells the story, how the friend appears, chapter style, colour palette, music, ending.
`python studio/variety.py next` proposes the next recipe.

- **Variety gate.** A new video must change at least 4 of the 7 choices compared with the last video, and at least
  3 compared with each of the 5 before it. It must also *feel* different on screen (mix of calls, narration and
  chapters). The storyboard checker refuses a video that fails this, so nothing reaches the GPU.
- **What changes on screen.** Palettes re-colour every frame; music styles swap the instruments (lo-fi, orchestral,
  synthwave, acoustic); chapters can be numbered cards, big date stamps or a running money counter; the friend can
  be on calls, in the room, in chat bubbles, or absent; structure, narration and ending change the script.

## 2. It learns from YouTube results
Every Sunday (`analytics.yml`): for each published video it reads views, % watched, thumbnail click-through rate,
subscribers gained and the retention curve.
- Each video gets a score relative to the channel's own average. Each format choice keeps a running score.
- The next recipe is picked by *Thompson sampling*: choices that worked are picked more often, but 30% of choices
  are always exploration, so the channel keeps trying new things instead of getting stuck.
- The biggest drops in the retention curve are matched to what was on screen at that moment, and the free AI turns
  them into short rules ("lessons") that the script writer must follow next time.
- The owner gets a Telegram report: results, what is working, and the suggested next format.

Needs the YouTube connection from Stage 8 (secrets `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`).
Until then the report only covers formats.

## 2b. The learning loops, end to end (checked 20 Dec 2026, tests in `tests/test_learning_loops.py`)
| Loop | Evidence | Written to | Used by (next film AND its Short) |
|---|---|---|---|
| Trends (Mon) | YouTube search in the channel's words + last brief's terms; niche videos and Shorts ranked by views / subscribers | `data/trends.json`: story_brief, search_terms (this year), title/hook notes, short_hooks, thumbnails | `research.topics` (searches + brief decide who is looked for), screenwriter plan, Short writer, thumbnail planner |
| Strategist (Sat) | niche outliers + our own videos: words (Kaggle), picture and sound (Gemini watches, retried later when busy, earlier weeks reused), our results (films and Shorts; a trailer Short counts with its film's rules) | `data/playbook.json` rules by area; trials kept only after 100+ views | hook/structure → plan; script/voice → plan and every chapter; title → plan and the title test; thumbnail → planner; short → Short writer; style → knobs frozen into the storyboard (camera, sound effects, graphics); voice energy |
| Analytics (Sun) | retention curves vs what was on screen (`data/timelines`, film and `-trailer`), thumbnail click scores | `videos.json` lessons and drops, `thumb_lessons.json`, `short_lessons.json` | plan + every chapter; thumbnail planner; Short writer; strategist (drops) |
| Title / thumbnail tests (daily) | YouTube's reach reports: clicks per impression, watch time | `title_lessons.json`, `thumb_lessons.json` (what won, in words) | plan's title, second-title test; thumbnail planner (and the winner's recipe is credited) |

Each film freezes what it was made with (`writer_progress.json` "learned": the rules, notes and style settings), so
a resumed film is written with one consistent set and its results judge exactly those rules.

## 3. It watches YouTube's rules
Every Monday (`policy_watch.yml`): it reads YouTube's monetization, altered-content, spam and advertiser-friendly
pages. If a page changed, the free AI explains in plain words what changed and what to do, and sends it to Telegram.
Copies and a change log are kept in `data/policies/`.

## Files
| File | What |
|---|---|
| `studio/formats.json` | the format choices |
| `studio/variety.py` | recipe picker, variety gate, learning |
| `studio/looks.py` | palettes, music styles, date stamps, counter, chat bubbles |
| `studio/analytics.py` | weekly results, lessons, report |
| `studio/policy_watch.py` | weekly policy check |
| `data/videos.json` | ledger of every video: recipe, features, results, lessons |
| `data/timelines/` | each video's timeline, to match retention drops to scenes |

## Thumbnails

Thumbnails are painted fresh for every video (same characters, posed for the thumbnail), follow research-based
rules, rotate layouts, and learn from each video's click-through rate, without rewarding clicks that don't stay.
Full rules, reasons and the learning loop: [THUMBNAILS.md](THUMBNAILS.md).
