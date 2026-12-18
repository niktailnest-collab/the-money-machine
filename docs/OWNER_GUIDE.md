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
   - **Approve** - it goes up on YouTube (with its trailer Short).
   - **Make it again** - say what should be different (or leave it empty for a fresh, better version).
   - **No** - the film is dropped and the studio moves on to the next story.

That's all. You never review scripts or pictures.

## What Telegram sends you
- **Daily update** (after 9:00 your time): what is being made and when the next film should reach you.
- **A link** when a film is ready for you.
- **Weekly report** (Sundays): how the published videos are doing and what the studio learned.
- **Weekly strategy notes** (Saturdays): the studio's strategist studies the best recent videos in our niche and
  our own films (their openings, pace, titles, thumbnails), and tells you what it will try next and how its last
  tries did. Its rules live in `data/playbook.json` and the writer, voices and thumbnails follow them.
- **Monthly trend check** (2nd of the month): which people and topics are getting attention on similar channels.
- **Rules check** (weekly): only if YouTube changed its monetization or AI-content rules.
- **Problems**: only if something needs you, which should be rare. Most problems fix themselves: a failed step
  is retried (soon, then once a day); a video that keeps failing for 3 days is dropped and the next one starts.

## How often
About **2 long films a month**, spread out (at least 12 days apart), plus one trailer Short per film and at most
one extra Short when viewers show a moment is truly the best. Films start by themselves once you've approved the
first one.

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
