# Shorts

Target: **3–5 Shorts a week** (owner decision D2; set `shorts_per_week` in `data/settings.json`, default 4).

## Where Shorts come from
1. **Trailer Short**: one per long video. It goes up together with the film and links to it.
2. **Cut-down Shorts**: three per long video (`studio/shorts_plan.py`). The AI picks moments that work on their
   own. Code then checks each one against the film's real timing (18–58 s), frames it (split call, or a crop around
   the speaker's face), and drops any that overlap the trailer too much. They are built in `film_cut.yml`,
   together with the trailer.
3. **AI-tool Shorts** (`studio/tool_shorts.py`): an honest Short of about 45 seconds on one real AI tool, presented
   by Mai, the channel's animated host. It is researched with verified quotes, has one idea and one honest
   limitation, and says "as of <month>" for prices. It is never sponsored-sounding and gives no money promises. Its
   format rotates (structure: one trick / hype vs reality / three facts / who it's for; hook style; palette;
   music). It runs through the same studio as the films: the script needs your OK, Kaggle paints and records it,
   the cut becomes the vertical Short, and the final Short needs your OK.

## Rules for every Short (and why)
- **A hook in the first 2 seconds.** Viewers swipe in about a second.
- **One idea.** Shorts that try to cover a whole story feel rushed.
- **Understandable with no context.** Most Shorts viewers have never seen the channel.
- **The last line loops back or asks one honest question.** Re-watches and comments help a Short spread.
- **Honest.** Nothing cut so it changes meaning. No advice and no "copy this". Same policy rules as the films.
- **Mixed sources.** Two cut-downs of the same film never run back to back when something else is waiting, so the
  feed doesn't look template-made (YouTube's inauthentic-content policy).

## The calendar
`studio/shorts_queue.py` keeps the queue in `data/shorts_queue.json`. On Shorts days (4 a week: Mon, Wed, Fri,
Sun), the conductor uploads the next Short after 09:30 India time.

Uploads stay private until Google's audit of the YouTube project is done. Until then, you publish them in
YouTube Studio when the bot tells you a Short is up.

Telegram commands:
- `/shorts`: show the calendar.
- `/tools`: get AI-tool ideas.
- `/toolshort 2` or `/toolshort Perplexity`: make one.
