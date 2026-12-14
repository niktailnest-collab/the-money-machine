# Owner guide: running Money & Machines from your phone

Everything runs by itself on free services. You talk to it through your Telegram bot.

## Making a long video
1. `/topics` - the studio finds real, well-documented stories and sends you a numbered list (a few minutes).
   Or choose someone yourself: `/make Danny Postma | HeadshotPro`.
2. `/pick 2` - research starts (1-2 hours, about 30 pages). Only facts it can prove with a quote from a real page are kept.
3. You get the **script** (12-16 minutes, 7-9 chapters: the list on Telegram, the full text as a link). Reply `/approve`, or `/change <what you want different>`.
4. If there are new people, you get a link with **6 faces and 3 voices** each. Reply `/cast danny 2 1`
   (face 2, voice 1) for each person.
5. Pictures and voices are made (2-4 hours on the free GPUs), the best pictures are picked automatically, and the
   film, its trailer Short, 3 more Shorts and the description are cut (2-4 hours). Then **3 thumbnails** are painted from scratch with the same
   characters and built in 3 different layouts (about 40 minutes); the AI picks one and says why.
6. You get links to **the thumbnails** and **the film**. `/thumb 2` picks a different thumbnail. Reply `/approve`, or `/change <notes>` - only the affected lines and
   pictures are redone.
7. After approval it uploads the film and the trailer Short to YouTube as **private** videos and sends you the links.
   `/publish` makes them public (until Google's audit passes, publish them in YouTube Studio instead).

Every format choice is varied automatically so no two videos feel the same, and every Sunday you get a report of
what worked. Every Monday the studio checks YouTube's rules and tells you if anything changed.

## AI-tool Shorts
`/tools` - ideas · `/toolshort 2` or `/toolshort Perplexity` - make one. You approve the script (and see the
maker's permission sentence if official app material is used) and the finished Short. `/shorts` shows the calendar.

## Other commands
`/status` where everything is · `/pause` and `/resume` · `/stop` drop the current video · `/help`

## When something goes wrong
- The bot tells you. Most failures are the free AI's daily limit: it waits and retries by itself
  (after 30 minutes, 90 minutes, then 4 hours).
- If it says a step failed 4 times, open the link it sends; `docs/TROUBLESHOOTING.md` explains common problems.
- Nothing ever switches to a paid plan. All costs are $0 (`docs/COSTS.md`).

## Your accounts (GitHub > Settings > Secrets and variables > Actions)
KAGGLE_USERNAME, KAGGLE_KEY, GEMINI_API_KEY, GROQ_API_KEY, OPENROUTER_API_KEY, TELEGRAM_BOT_TOKEN,
TELEGRAM_CHAT_ID, and (optional, recommended) TAVILY_API_KEY for better web search, YT_CLIENT_ID,
YT_CLIENT_SECRET, YT_REFRESH_TOKEN for YouTube uploads and analytics (step by step: docs/YOUTUBE_SETUP.md).
