# Owner guide: Money & Machines runs by itself

You don't need to do anything for the studio to work. It finds stories, researches them, writes, paints the
places, records voices, animates the characters, edits, makes thumbnails and uploads to YouTube on free services,
and it improves itself.

**The look (since 18 Dec 2026):** a 2D cartoon. The people are drawn characters, each with its own clear look
(hair, clothes, colours), who move, gesture, react and talk with lip sync. They act on AI-painted backgrounds of
the real places in the story. Every line on screen says who is speaking. Shorts are drawn upright and follow
whoever is talking.

## Your part (the only thing you do)
1. A Telegram message arrives with a link when a **film is finished**.
2. Open the link, watch the film, and if you like, pick one of the thumbnails.
3. Press one button:
   - **Approve** - it goes up on YouTube **right away**. Only if another film went public in the last 2 days does
     it wait (YouTube publishes it by itself at 7:30 pm India time on its day). Its trailer Short goes public
     **a day after** the film, never at the same time. Telegram tells you both dates.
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
| 📺 On YouTube | Uploaded; shows when it goes public | Nothing |
| ⏳ / ⚠️ ... failed again / GPU hours used up | A step is retrying or waiting for free quota | Nothing (it continues by itself) |
| 📊 Daily update, weekly report, strategy notes, trends | Information | Nothing (read if you like) |
| Anything asking you to renew or reconnect (YouTube, Zapier) | A login expired | Follow its one-line instruction |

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
TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, ZAPIER_MCP_URL (uploads), YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN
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
