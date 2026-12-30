# What the studio has, and what really works (26 Dec 2026)

**30 Dec 2026: why hardly anybody saw the films, and what was changed.** YouTube showed each film only about 10 to 40 times. Three causes: subjects nobody searches
for (the story search was told to skip known companies), thumbnails and titles from one mould with names strangers don't know, and Shorts that were words on
coloured grounds. Changed: `studio/demand.py` measures on YouTube how many strangers watch a subject, and nothing below its bar is started by itself; `studio/board.py`
is an art director that orders painted pictures for exactly this film (about one line in four), its Short (a new one every two seconds) and three thumbnails;
titles are written eight at a time with what people really type (`asked.json`) and put in order by an AI that plays a stranger; description, tags and hashtags belong
to the film; a Short's first line must stop a stranger or it is written again. Without pictures or free AIs everything falls back to the way before.
**Tried on real material the same day** (story of Claire Vo, slug `chatprd-look`, never published): 22 upright and 34 wide pictures and three thumbnails painted in
2 h 25 min on Kaggle, 10 of 59 not quite as asked; the Short (36.6 s, 22 pictures) and the thumbnails look like film stills instead of slides. `reel/camera.py` moves the camera
through every painted picture by its depth, and drawn figures stand before those pictures. A known company is researched in the press (`research.press`): the first try on OpenAI brought 66 facts without one about today's
income and with wrong years, the second 173 facts, 142 from serious outlets, with revenue, losses and commitments up to December 2026. **Not seen yet:** a whole film
made from start to finish under these rules (the first one is OpenAI), and whether it brings views.
A known subject is necessary, not enough: about 30 small channels with films on "how AI companies make money" got a median of about 40 views.

**Changed in the night of 26-27 Dec 2026** (see the sections below for the state before): the reasons why the studio's own scripts failed were found and
fixed (years read as false figures, cartoon lessons, a judge that couldn't judge, no interviews, no writer once the free AIs were used up). The proof, one film
made by the studio alone (`chatprd`), is under way; until it is finished, "script writing" stays **not proven**. New: `studio/craft.py` (learning from its own
scripts), `tools/yt_agent/`, podcasts in the research, step `doc_draft`. The studio's own model on
Kaggle (Qwen3.8 27B) **failed** its first exam (3 of 13 script mistakes, 1 of 12 picture mistakes) and wrote a weak trial script: it only drafts when Google's
writer had two days and didn't finish, and it does not watch films (`own_eyes` stays off). A whole film was uploaded directly to YouTube on 26 Dec: works.
**27 Dec:** Google's free Gemini 4 models are used now: Hydrogen judges first (good script 6.8, weak one 3.4 in the exam), Helium writes first (exam `pens`). About 20 free
questions a day each. Flash-Lite, with the big allowance, takes the small jobs again; it had been left out by a fault.

Checked by reading the code, the run history of this week, the data files and the finished films, not by trusting green tests.
"Works" means: seen doing its job on a real film or a real upload.

| Part | State | What was seen |
|---|---|---|
| Schedule, restarts, retries (`conductor.py`) | works | runs all day by itself, carries on after failures; watchdog clean on 25 Dec |
| Approval by phone, website, Telegram | works | two films approved and published that way |
| Upload to YouTube, direct | works for a test clip | 26 Dec, unlisted clip up and removed; a whole film with thumbnail and planned publishing not yet seen. Zapier is only the spare (20 of 100 tasks used in December) |
| Research with sources | works, uneven | 299 facts for Base44, errors found and fixed by hand on 24-25 Dec; no rule yet that two independent sources are needed |
| Story choice | half | now compares and marks stories; has not yet picked one that became a film |
| Script writing by the free AIs | **not proven** | no documentary script by the studio alone has been accepted so far. The biggest open point |
| Script judge | **fault fixed 26 Dec** | it saw only the oldest half of the facts (46 to 68 of up to 110) and could call true lines unsupported; now it gets every fact the script names. Effect on real scripts not seen yet |
| Free length and shape of a film | new, tested, not seen on a real script yet | no fixed minutes or chapters (technical limit about 40 minutes); the last films' way of telling is shown to the writer so that he chooses another |
| Beginner check | new, tested, not seen on a real script yet | a second AI that knows nothing hears only the script; what it doesn't understand is mended in its chapter |
| Shorts of their own | new; making one without a film really rendered, writing one not seen yet | see `docs/SHORTS.md` |
| Source check by AI | **not passed** | 7 of 13 planted mistakes found, 8 false alarms (its own exam, 26 Dec) |
| Narrator (Gemini voice) | works | one voice through the whole film, read back and checked; 10 free requests a day |
| Making the film: cartoon look | works, retired | two films published; owner not satisfied with the look |
| Making the film: desk room (`identity/`) | works, limited | one room, eight kinds of picture, 6 to 10 GPU hours a film |
| Making the film: **story engine (`reel/`)** | **new, works** | whole film, Short and thumbnails drawn on GitHub in under 20 minutes without a GPU; 35 kinds of picture; a look per film |
| Directing by a free AI | half | first chapter right after one correction; then the day's free questions were used up. A real film now waits and carries on the next day, with 4 questions instead of 9 |
| Layout, emptiness, loudness, length checks | works | measured on the drawing itself, so no false alarms seen |
| Watching a film with a vision AI | not passed | the outside AIs are too scarce, our own on Kaggle was still being examined on 26 Dec |
| Learning from viewers | runs, nothing to learn from yet | the films were shown to a few dozen people; far too little to judge a style or a title |
| Self-repair ("doctor") | works for small code faults | one real fix that held (18 Dec) |
| Cost | $0 | nothing paid, no card on file |

## Kept, replaced, no longer needed
- **Kept:** everything up to the recorded narrator, and everything after the finished film.
- **Replaced for new films (26 Dec 2026, owner's yes):** the desk-room picture step, by the story engine. No film has gone through the live studio with it from start to finish yet.
- **No longer needed for new films:** the cartoon engine (`engine/`, `studio/screenwriter.py`, `studio/film.py`, about 6,000 lines),
  the lab workflows (`lab_*.yml`, `modern_*.yml`), AI-tool Shorts. Nothing has been removed: that is the owner's decision.

## Biggest risks, in order
1. Scripts: until the studio writes one that passes, no new film starts without a person.
2. Free AI allowances: one busy day (exams, tests) leaves nothing for the film.
3. GitHub's terms: heavy use of free machines is tolerated, not promised.
4. Reach: with so few views, the learning loops have nothing to work with for weeks.

## Switch-over (26 Dec 2026, owner's yes)
New long films use the story engine (`data/settings.json`: `"look": "story"`). Film 1 (base44), already under way, keeps the earlier look.
Back to how it was: set `"look": "documentary"`. Everything as before the merge: commit `24aa9176`.
