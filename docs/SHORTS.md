# Shorts (current: 26 Dec 2026)

**A Short is a product of its own** (owner, 26 Dec 2026): complete, under 60 seconds, never a trailer, a teaser or a piece of a film.
Rules for the writer: `docs/skills/WRITE_A_SHORT.md`. Written from the facts, not from the film's script (`doc_write.make_short`); then a "stranger" AI
that sees nothing else must find it clear, complete and worth watching, else it is written again (3 times). At most 140 words, and the recording itself is
measured: over 59.5 seconds it is written shorter.
- **With a film:** each film still gets one, with its own idea. It goes up a day after the film.
- **Without a film** (`"own_shorts": true`): from stories the search marks as good for a Short, and from research that turned out too thin for a film.
  Up to `shorts_per_week`, pauses while 2 wait for the owner. Steps: research, doc_write, doc_prepare, doc_cut, his OK, Shorts calendar (posted on Mon, Wed, Fri).
  No graphics card needed.
Nothing goes up without his Approve; Approve uploads and publishes (he confirmed this on 26 Dec 2026).

**Since 30 Dec 2026:** a Short is cut from upright pictures painted for its own lines, a new one about every two seconds (`studio/board.py` orders them, `reel/camera.py` moves
through them), with two or three big words at a time that follow the voice, and nothing else written on the picture. The first line must stop a stranger (7 of 10) or the Short is
written again. When too few pictures were painted it is drawn the old way.

## Before that (20 Dec 2026, drawn films)

**Now:** each film gets ONE Short with its OWN ~45-second script, written for people who never saw the film
(owner, 19 Dec 2026: clips cut from a film don't make sense on their own). `studio/short_plan.py write_story`
writes it (narrator-led: who, what they risked, what went wrong, the result; ends on the question the film
answers), a cold-read AI must understand it or it is rewritten, its lines (S01...) are voiced with the film on
Kaggle, and `studio/trailer.py build_story` draws it upright with the film's sets, people, graphics, effects and
sounds. It goes public a day after its film; its title is its own hook. It learns from Shorts results
(`analytics.short_lessons`), the strategist's "short" rules and the trend check's Shorts notes.
A clip cut from the film is only a fallback when the Short can't be drawn, and the old extra "best moment" clip
Shorts are OFF for drawn films. AI-tool Shorts stay paused (`data/settings.json` "tool_shorts": false).

The sections below describe the older clip-based Shorts system (kept for older, non-drawn films).

# Shorts

Target: **3–5 Shorts a week** (owner decision D2). Set to **3** in `data/settings.json` (`shorts_per_week`), because
long videos now come first and only the best moments become Shorts (owner, 13 Dec 2026). Raise it when more
good tool Shorts are ready.

## Where Shorts come from
1. **Trailer Short**: one per long video. It goes up together with the film and links to it.
2. **Cut-down Short**: at most ONE per long video, and only if a moment is truly strong on its own (the AI scores
   each candidate 1–10; below 8, none is made) (`studio/shorts_plan.py`). Code checks it against the film's real
   timing (18–58 s) and drops it if it overlaps the trailer too much. They are built in `film_cut.yml`,
   together with the trailer.
3. **AI-tool Shorts** (`studio/tool_shorts.py`): an honest Short of about 45 seconds on one real AI tool, presented
   by Mai, the channel's animated host. It is researched with verified quotes, has one idea and one honest
   limitation, and says "as of <month>" for prices. It is never sponsored-sounding and gives no money promises. Its
   format rotates (structure: one trick / hype vs reality / three facts / who it's for; hook style; palette;
   music). It runs through the same studio as the films: the script needs your OK, Kaggle paints and records it,
   the cut becomes the vertical Short, and the final Short needs your OK.

## Framing (9:16)
Every Short fills the whole vertical screen. Close-ups and talking shots use a full-height 9:16 window that follows
the main face through the shot (an anime face finder checks a frame every 0.4 s and the window glides between them),
then a gentle sharpen after the blow-up. Video calls stack the two faces, one above the other. Official app footage
in tool Shorts is the only thing shown whole over a blurred background, so screens stay readable.

## Rules for every Short (and why)
- **A hook in the first 2 seconds.** Viewers swipe in about a second.
- **One idea.** Shorts that try to cover a whole story feel rushed.
- **Understandable with no context.** Most Shorts viewers have never seen the channel.
- **The last line loops back or asks one honest question.** Re-watches and comments help a Short spread.
- **Honest.** Nothing cut so it changes meaning. No advice and no "copy this". Same policy rules as the films.
- **Mixed sources.** Two cut-downs of the same film never run back to back when something else is waiting, so the
  feed doesn't look template-made (YouTube's inauthentic-content policy).

## The calendar
`studio/shorts_queue.py` keeps the queue in `data/shorts_queue.json`. On Shorts days (3 a week: Mon, Wed, Fri), the conductor uploads the next Short after 09:30 India time.

Uploads stay private until Google's audit of the YouTube project is done. Until then, you publish them in
YouTube Studio when the bot tells you a Short is up.

Telegram commands:
- `/shorts`: show the calendar.
- `/tools`: get AI-tool ideas.
- `/toolshort 2` or `/toolshort Perplexity`: make one.

## Keeping the calendar fed (automatic)
The conductor counts the Shorts ready in the calendar plus the AI-tool Shorts being made. Below 4, it looks for new
AI tools by itself (at most once a day) and queues the best one not already covered. A tool Short may start while a
long video only waits for the next day's free AI, so Shorts don't stall behind a long script. The owner still
watches and approves every Short before it enters the calendar (`/stop short-<tool>` skips one).

## Explainer cards ("how it works")
When the maker's press kit allows no media use, `studio/demo_cards.py` draws 3 explainer cards (deliberately not app screens: no window, no buttons) in the channel's
own design (not the tool's): no logo, no copied interface, the tool's name as plain text, and an "ILLUSTRATION" tag
on every screen plus the credit "Illustration, not the real app". What they show comes only from verified research
claims. They go into `media/media.json` like press-kit files, so the writer can use them as `media:` shots.
