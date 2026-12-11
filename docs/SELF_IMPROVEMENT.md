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

## Thumbnails: same channel, different look every time

Every thumbnail carries the channel's fixed look: an anime still from the film, the gold **M&M** badge top-left,
Poppins Bold lettering with one word or number in an accent colour. What changes per video is the layout
(face + words, big number, before/after split, question, scene + title), the text side, the accent colour and the
picture. `studio/thumbnail.py` makes 3 different layouts, drops any that look too close to the last 6 thumbnails
(picture fingerprint) or reuse the last video's layout, and the free AI vision model picks the clearest. History is
kept in `data/thumbs/`. The owner can choose another with `/thumb N`; all 3 can go into YouTube's "Test & compare".
Thumbnail text must only use facts that are in the film (approximate numbers keep their "~").
