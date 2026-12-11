# Troubleshooting (plain language)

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
