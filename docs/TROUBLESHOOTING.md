# Troubleshooting (plain language)

## The owner normally does nothing
The studio repairs itself (studio/conductor.py, `count_failure` and the error counter in `main`):
- A failed step is retried after 0, 30 and 90 minutes, then once a day. After 3 days of failing, the video is
  dropped and the next story starts (an approved film's upload is never dropped: it keeps retrying daily).
- A step whose run hangs past its job's own limit is cancelled and retried. A step whose output can't be read
  three rounds in a row is run again.
- "Free AI allowance used up" (real HTTP 429s only) waits for the daily reset, at most 6 times in a row.
- Kaggle: an errored/cancelled notebook is a failure (retried as the same job, not a whole new film); a finished
  notebook whose outputs failed to publish can be published without rerunning (`{"retry_now": slug, "fetch": true}`
  in ops/ADD_VIDEOS.json); `ops/KAGGLE_PEEK` (a notebook slug) writes its status and log tail to
  ops/KAGGLE_PEEK_RESULT.
- Uploads never post twice: ids are saved the moment YouTube returns them (episodes/<slug>/upload.json,
  data/shorts_queue.json), and uploads always go to the Money & Machines channel's Zapier connection.
- `ops/ZAPIER_CHECK` writes a secret-free connection check to ops/ZAPIER_CHECK_RESULT.

## For a developer

| What you see | What it means | What to do |
|---|---|---|
| Kaggle job "waiting" for hours | Kaggle's free GPU queue is busy | Nothing; it starts on its own. Jobs have time limits |
| Kaggle download fails with 429 | Too many files downloaded too fast | The job now deletes its temporary files; run the fetch again later (`kaggle/FETCH`) |
| "storyboard problems" | The storyboard has a mistake | Read the list; each line says which shot or line is wrong |
| A face doesn't move its mouth | MediaPipe didn't find the anime face | Add `"face": [x, y, w, h]` for that shot in `pick.json` and cut again |
| Cut job killed (exit 137) | Ran out of memory | Fewer talking close-ups in one beat, or re-run (memory use is usually fine) |
| Rhubarb download broken | GitHub hiccup | The workflow retries 4 times; re-run if it still fails |
| Telegram test message refused | The chat ID is wrong or the bot was never started | Use your own ID from @userinfobot in `TELEGRAM_CHAT_ID`, and press Start on the bot |
| Groq says 403 | Groq blocks requests with no program name | Send a User-Agent header (already done in the key check) |
| A voice sounds like the wrong gender | Pitch numbers can mislead | The owner picks by ear; recast with more seeds |

## "AI busy or out of free quota" when picking takes or thumbnails
Google's free vision AI allows only a few requests a day, and free OpenRouter vision models are often overloaded.
So paintings are now judged on the Kaggle GPU itself by an open model (Qwen3-VL, `studio/local_vl.py`), right after
painting: the film job writes `kaggle_pick.json`, the thumbnail job builds the thumbnails, and the GitHub
workflows just use them. The online AIs are only a backup. If the Kaggle picker failed, the pick workflow falls
back to the online AIs; if those are out too, the conductor retries after 30, 90 and 240 minutes.


## Cartoon films (drawn characters on painted sets)
- **A scene shows the wrong people or gestures**: the staging is in the storyboard, beat by beat (`scene`: `who`,
  `acts`, `moods`, `insert`). Fix it there and restart the cut (`{"restart": slug, "step": "cut"}`).
- **A set has a person in it** (a poster, a photo): the picker should reject it; if one slips through, restart the
  paint step for that set only: `{"restart": slug, "step": "paint", "lines": "none", "shots": "<set id>"}`.
- **Two characters look alike**: change one character's `design` in the storyboard (hair, top, top_color), or run
  `python studio/designer.py <slug>` after removing both designs; real people keep theirs in `data/design_bank.json`, saved under their full name.
- **Start a film over in a new style**: `{"restart": slug, "step": "draft", "fresh": true}` (forgets the old
  pictures, voices and cuts; keeps the script).
