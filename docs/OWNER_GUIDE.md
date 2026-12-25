# Owner guide: Money & Machines runs by itself

You don't need to do anything for the studio to work. It finds stories, researches them, writes, paints the
places, records voices, animates the characters, edits, makes thumbnails and uploads to YouTube on free services,
and it improves itself.

**The look (since 25 Dec 2026, on trial for the next 2-3 long films):** modern business documentaries, "One place, one
light" (`identity/README.md`). One narrator tells a true story; counted coins, little paper people, printed cards and
real web pages appear on one desk by one window, mixed with labelled AI scenes. After those films, their results decide
whether the look stays. (The earlier 2D cartoon look still works: `data/settings.json`, `"look": "cartoon"`.)

## Your part (the only thing you do)
1. A Telegram message arrives with a link when a **film is finished**.
2. Open the link, watch the film, and if you like, pick one of the thumbnails.
3. Press one button:
   - **Approve** - it goes up on YouTube **right away**. Only if another film went public in the last 2 days does
     it wait (YouTube publishes it by itself at 7:30 pm India time on its day). Its Short is uploaded
     **on its own, at least an hour later**, and scheduled to go public **a day after** the film. Telegram tells you both.
   - **Make it again** - tick what you don't like: 🎬 the long film, 📱 the Short, 🖼 the thumbnail, 🔤 the title,
     📝 the description (any mix), or ♻️ everything fresh - and optionally say why. Only those parts are redone
     (a new title takes minutes, new thumbnails about 30 minutes, a new Short or film a few hours), then the link
     comes again. In Telegram, `/change <what's wrong>` shows the same choices as buttons.
   - **No** - the film is dropped and the studio moves on to the next story.

That's all. You never review scripts or pictures. Before the link reaches you, the studio's **final check**
has already looked at the film, the Short and the thumbnails and fixed what it could. If something is left, the
message says so in one or two plain lines (e.g. "In the thumbnails: words cover Tony's face") - you just decide
Approve, Make it again or No.

### Every message, and what to do
| Message starts with | What it means | What you do |
|---|---|---|
| 🎬 ... is ready to watch | A film is finished | Watch it, press Approve / Make it again / No |
| 🔎 The final check noticed | Something it couldn't fix by itself | Look at that part, then decide as usual |
| 🔧 ... repainting | The final check found a problem and is fixing it | Nothing |
| 📺 The film is on YouTube / On YouTube | Uploaded; its Short follows about an hour later | Nothing |
| ⏳ / ⚠️ ... failed again / GPU hours used up | A step is retrying or waiting for free quota | Nothing (it continues by itself) |
| 📊 Daily update, weekly report, strategy notes, trends | Information | Nothing (read if you like) |
| Anything asking you to renew or reconnect (YouTube, Zapier) | A login expired | Follow its one-line instruction |
| 🐕 Watchdog: something has stopped or is stale | A regular job hasn't worked for a while | Read "What you can do" under each line - usually nothing |
| 🛡 Takedown for ... | Your /takedown was done | Nothing (fix and re-publish by hand only if you want) |

## What Telegram sends you
- **Daily update** (after 9:00 your time): what is being made and when the next film should reach you.
- **A link** when a film is ready for you.
- **Weekly report** (Sundays): how the published videos are doing and what the studio learned.
- **Weekly strategy notes** (Saturdays): the studio's strategist studies the best recent videos in our niche and
  our own films (their openings, pace, titles, thumbnails), and tells you what it will try next and how its last
  tries did. Its rules live in `data/playbook.json` and the writer, voices and thumbnails follow them.
- **Weekly trend check** (Mondays): which people, tools and angles are rising on similar channels right now, and who watches us. It rewrites the brief for which stories to look for, so the channel moves with the times instead of staying fixed.
- **Rules check** (weekly): only if YouTube changed its monetization or AI-content rules.
- **Problems**: only if something needs you, which should be rare. Most problems fix themselves: a failed step
  is retried (soon, then once a day); a video that keeps failing for 3 days is dropped and the next one starts.

## How often
**At least 4 long films a month, more is fine** (owner, 20 Dec 2026): the next film starts as soon as the last
one is made, one after another, pausing only while 2 films wait for your OK. Each gets one Short (a day after the film) with
its own script, made for people who never saw the film. (Extra Shorts cut from a film are off: a clip doesn't make
sense without the film.) The free GPU and AI
allowances are the only speed limit.

## The menu (whenever you're curious)
Send **/start** (or tap it in the bot's "/" list) and pick a button: 📊 Progress · ⏰ Next film ·
🩺 Channel health · 🧭 Plans · 📈 Latest results · 📚 What it learned · 💡 Next story ideas · 🎬 Shorts ·
✍️ Suggest a person (then just type e.g. "Danny Postma, HeadshotPro") · ⏯️ Pause / Resume · 🌐 Review site.
Nothing to remember; the old typed commands still work (`/help`).

## Your accounts (GitHub > Settings > Secrets and variables > Actions)
KAGGLE_USERNAME, KAGGLE_KEY, GEMINI_API_KEY, GROQ_API_KEY, OPENROUTER_API_KEY, TAVILY_API_KEY,
TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, ZAPIER_MCP_URL (optional spare route to YouTube), YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN
(YouTube stats for learning and trends; docs/YOUTUBE_SETUP.md). Everything costs $0 (docs/COSTS.md).

If a key stops working (for example Google cancels the YouTube refresh token), the studio keeps making films; only
the learning from YouTube's numbers pauses until the key is renewed.

## The studio builds what it needs (20 Dec 2026)
When the weekly study learns an idea the animation engine can't do yet (a new kind of graphic, a gesture, a
full-screen effect, a sound, an object a character holds, a way to move between scenes), the **builder** makes it
by itself, usually within a day (up to 3 ideas a day when several wait): it writes the new feature as
a separate file in `engine/extras/`, and keeps it only if the code is safe, every test passes, and an AI looking at
a test picture agrees it shows the idea and looks right. You get a "🛠 The studio built itself a new ..." message,
and the next films can use it. 🧭 Plans shows what is being built. Your own ideas: send `/build <idea>` in Telegram,
e.g. `/build a ticking countdown timer for deadlines`.

**What the films can already do (20 Dec 2026):** besides the original charts and icons, the workshop has 17
animated graphics (a printing receipt, growing cash stacks, phone notifications, a progress bar, before/after,
a ranking board, flipping calendar, countdown stopwatch, quote card, flowchart, comparison bars, globe with pins,
inbox counter, pie chart, search box, price tag, a drawer that reveals a tool), 14 effects (punch-in zoom, screen
shake, tense vignette, gentle glitch, sparkles, freeze-frame with a label, split screen, rain, snow, confetti,
money rain, speed lines, flashback, spotlight), 12 gestures (cheer, whisper, typing fast, idea, head in hands,
clap, hold up, arms wide, stop, fist pump, counting, nervous), 12 props characters hold or keep on their desk
(coffee, cash, envelope, contract, trophy, notebook, money bag, microphone, card, plant, energy drink, light
bulb), 5 scene transitions (iris, colour swipe, dip to black, blinds, spinning coin) and 14 made-in-code sounds.
The writers see all of them and use them where they fit. To look at them: `python studio/builder.py --sheet
out.png`. Limits that stay: $0 (it asks you for a free key if an idea
truly needs an outside service), YouTube's rules, no real logos or famous characters, nothing that could break the
studio.

## Thumbnails and titles test themselves (20 Dec 2026)
Every film runs two tests on YouTube, one after the other, judged by YouTube's own numbers (how many people who saw
it clicked, and whether they kept watching): first its second thumbnail for a week against the first, then a second
honest title for a week against the first. The winner stays, and the result becomes a lesson the next films'
thumbnails and titles follow. Telegram tells you when a test starts and who won ("🧪 ..."). A test with too few
viewers ends "not enough data" and the original stays. Clickbait can't win: more clicks with less watching loses.

## Safe for the long run (21 Dec 2026)
The studio now looks after the problems that only show up after months on its own (details for a helper:
`docs/FUTURE_PROOFING.md`):
- **Never the same person twice.** It remembers everyone it has made a film about, is making, or gave up on, however
  their name is written, and the same product told through another founder. A story it gave up on (too few sources)
  may be tried again after about 2 months. If you say No to a film, that person isn't picked again by itself.
- **Each film feels different.** The writers see the last films' titles, Short openings, thumbnail words and places,
  and a title too close to a recent one is rewritten.
- **Storage stays small.** Every day old files nobody needs are deleted from GitHub (what a film still needs is
  kept; a finished film's files for 2 months).
- **Rules stay fresh.** The strategist keeps only a few rules per area, refuses rules that contradict others or
  come back after failing, and re-checks rules that worked once they are 4 months old.
- **Free limits are counted.** Zapier's monthly tasks and YouTube's daily allowance are counted; tests and
  playlists wait when they run low, so uploads always come first. It never pays for anything.
- **One watchdog message, not a flood.** Every day it checks that every part still works. You hear from it only if
  something stopped, in plain words with what you can do (usually nothing), and at most a reminder a week.
- **If the YouTube stats key stops working** (Google does this after 7 days if the Google app is still in
  "Testing"), you get one message with the exact steps to renew it. Films and uploads keep going meanwhile.
- **Keys stay secret.** A check fails if a key is ever saved in the project, and messages hide keys.

### If someone asks to be removed (or a fact is wrong)
Send `/takedown Name | why`, for example `/takedown Tony Dinh | asked by email to be removed`. Their videos (film
and Short) become **private** on YouTube right away (nothing is deleted), Shorts waiting to be posted are cancelled,
a film about them still being made is stopped, and the studio never makes a film about them again. Telegram tells
you exactly what was done. To correct a fact instead, you can later fix and re-publish the video by hand in YouTube
Studio.

### Two numbers you may change (only if your plan changes)
In `data/settings.json`: `zapier_tasks_month` (your Zapier plan's tasks a month, 100 if not set) and
`yt_units_day` (10000).

## Leo, the channel's regular friend (21 Dec 2026)
Every film has the same made-up friend, **Leo**: glasses, light-blue shirt, the same voice and personality (a curious,
fair sceptic who asks "how exactly?" and "what did it cost?"). His whole profile is in `data/companion.json`; changing
it there changes Leo in every new film. Real people are always designed to look different from him.

## The look (upgraded 21 Dec 2026, owner approved)
People are sized to the painted rooms and shaded by each room's own light (brighter towards the window, lamp or
screen, darker away from it); faces, hair, clothes, arms and legs are shaded so they read as round, with soft
clothing folds and warm, thin outlines. Every frame gets the same finish: a soft glow around bright things and gently
darker corners, so the room and the people look like one picture. The camera slowly pushes in during each shot, the
speaker leans into what they say and the listener nods. Shorts frame the speaker a little closer.
