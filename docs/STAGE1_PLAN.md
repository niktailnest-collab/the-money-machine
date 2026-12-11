# Stage 1: plan (decided by the owner, 11 Dec 2026)

Stage 0 is closed (see `docs/STAGE0_REPORT.md`). This is Stage 1 from `PROJECT_BRIEF.md` §8: confirm the architecture, check today's free-tier limits, the cost table, the risks, and the decisions only the owner can make.

## 1. How the studio will work (simplest design that is free)

```
Owner (Telegram)
   │  "topics" / pick / approve / reject
   ▼
GitHub Actions (free on a public repo) ── the "office"
   ├─ Research + script agents  → free AI APIs (Gemini, then Groq, then OpenRouter free models)
   ├─ Claim ledger + fact check → sources stored per claim
   ├─ Picture + voice jobs      → Kaggle free GPU (2× T4), results come back as GitHub releases   [working today]
   ├─ Cut, talk, mix, captions  → GitHub CPU runners                                             [working today]
   ├─ Quality gates             → facts, licences, loudness, flashes, captions
   └─ Upload as PRIVATE         → YouTube Data API → link sent to the owner on Telegram → owner taps Publish
State: small JSON files on a `data` branch. Dashboard: a static GitHub Pages page that reads them.
```

What changes from the brief, because of Stage 0:
- Pictures are anime stills from SDXL on Kaggle's GPU, not Blender plates. Voices are Chatterbox + Dia, not Kokoro.
- After the first month the owner won't have Claude, so the **script agent must run on the free AI APIs**. It will follow the exact story rules and templates we locked (chapters, characters speak, no advice framing), and the owner still approves every long script.

## 2. Free services, checked 11 Dec 2026

| Service | What we use it for | Free limit today | Source |
|---|---|---|---|
| GitHub Actions (public repo) | Cutting, mixing, scheduling, the bot | Standard runners are free and unlimited on public repos; about 6 hours per job | docs.github.com (runners reference, Actions billing) |
| Kaggle notebooks | Pictures and voices on GPU | About 30 GPU hours a week, 12 hours per session; Kaggle shows the exact number in the account settings | Kaggle docs and 2026 guides |
| Gemini API (Google AI Studio) | Research, scripts, frame checks | Free tier exists with low per-minute limits (about 5–15 requests a minute, per project). Free-tier prompts **are used by Google to improve products**, so we never send private data | ai.google.dev pricing and rate-limits pages |
| Groq | Backup AI | Free plan, no card; capped by rate limits; going over returns an error, never a charge | console.groq.com/docs/rate-limits, Groq community |
| OpenRouter | Second backup AI (free models only) | Free models with daily caps (to be checked when the key exists) | openrouter.ai |
| Telegram Bot API | Owner's remote control | Free | core.telegram.org |
| Cloudflare Workers (optional) | Instant replies from the bot | 100,000 requests a day free | developers.cloudflare.com/workers/platform/limits |
| YouTube Data API | Upload, thumbnails, playlists | 10,000 units a day for most calls, plus a separate bucket of 100 uploads a day. Uploads from an **unverified project stay private** until Google's audit passes | developers.google.com/youtube/v3 (videos.insert, quota pages) |
| GitHub Pages | Dashboard | Free on public repos | docs.github.com |

**Monthly cost: $0.** Nothing above needs a card. If any free route turns paid, the system stops using it and tells the owner.

## 3. Licences of what we already use (to go into `assets/LICENSES.csv` in Stage 2)

SDXL base 1.0 (CreativeML Open RAIL++-M: commercial use allowed, with use rules), IP-Adapter (Apache-2.0), Depth Anything V2 **Small** (Apache-2.0; the bigger versions are non-commercial, so we stay on Small), Chatterbox (MIT), Dia 1.6B (Apache-2.0), Whisper (MIT), LivePortrait (code MIT; weight licence to be re-checked in Stage 2), Rhubarb Lip Sync (MIT), MediaPipe (Apache-2.0), FFmpeg (LGPL/GPL tool, output not covered). Music and sound effects are made in code by us.

## 4. Risks and how each is handled

| Risk | What we do |
|---|---|
| Kaggle queue is slow or the weekly quota runs out | Run picture jobs a day ahead; a long video uses about 2 of the 30 weekly hours; the system waits and retries rather than failing |
| Free AI models get renamed or retired (Google retired the Gemini 2.5 models in Oct 2026) | Models are read from a config file, never hard-coded; automatic fallback Gemini → Groq → OpenRouter; Telegram alert on every switch |
| YouTube's "inauthentic / mass-produced content" rules | One real, researched story per long video, different cast and story every time, owner approval, a similarity check against past videos |
| Wrong facts about real people | Claim ledger (every number needs 2 sources or 1 primary source, self-reported numbers labelled), dramatisation note, correction process |
| Depicting real founders | Generic anime characters that don't copy real faces, no logos or real screenshots (needs decision D1) |
| Uploads stuck as private | Expected until Google's audit; the owner taps Publish in YouTube Studio |
| GitHub pauses scheduled jobs after 60 days with no activity | A small keep-alive job |
| The owner loses Claude's help after month one | Plain-language repair guide, troubleshooting doc, and the watchdog agent (brief §18.10) |

## 5. Decisions (owner answers, 11 Dec 2026)

- D1: keep generic anime characters, labelled as dramatisation. D2: 2 long a month + 3–5 Shorts a week. D3: GitHub checks Telegram every few minutes. D5: yes, section 19 added to the brief. D4: accounts still to be created.

Original questions:

- **D1. Real founders on screen.** The brief says "never cartoon versions of real CEOs". Episode 1 showed Pieter Levels as a generic anime character (not his real face) with a dramatisation note. Keep doing this, or switch to showing only fictional stand-ins?
- **D2. How many videos.** The brief says 5 Shorts a week and 2 long videos a month. You said quality over quantity. Recommendation: **2 long videos a month + 3–5 Shorts a week** to start.
- **D3. Telegram remote.** (a) a GitHub job that checks for your messages every few minutes (no new account, replies take a few minutes), or (b) a free Cloudflare Worker (instant replies, needs a Cloudflare account). Recommendation: start with (a).
- **D4. Accounts and keys.** Today only Kaggle is connected. Still needed (all free, I'll give click-by-click steps, and keys go only into GitHub Secrets, never into chat): Gemini API key, Groq API key, OpenRouter API key, Telegram bot token plus your Telegram user ID, and a Google Cloud project with the YouTube Data API for the channel.
- **D5. Update the brief.** Add a short section 19, "Owner decisions, Dec 2026", recording the locked anime format, voices and Kaggle rendering, so future work follows them. Earlier sections stay as history.

## 6. The next stages after this one

Following the brief's order ("build Shorts end to end first"):
1. **Stage 2, repo and structure:** move the working code into the brief's folder layout, licence ledger, style guide for the locked look, secrets handling, tests.
2. **Stage 3, research and scripts:** topic shortlist, claim ledger, multi-pass script agent on the free APIs, tested on 3 topics.
3. **Stages 4–7:** mostly built during Stage 0; they get turned into automatic steps driven by a storyboard file.
4. **Stages 8–9:** Telegram approvals, private upload, schedule, dashboard, alerts.
5. **Stage 10:** one full video and its Shorts made end to end by the system, with every gate.
