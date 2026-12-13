# Money & Machines

An automated, cloud-run animated YouTube studio for the channel **Money & Machines**.

The channel makes:

- **Business documentaries:** real, sourced stories about how companies and people built money-making businesses.
- **AI tool coverage:** new AI tools and major updates, but only real and good ones.

Planned output:

- 2 long videos per month (12-16 minutes: a real person's full journey and exactly how they did it)
- about 12 Shorts per month (a trailer per film, at most one strong moment per film, honest AI-tool Shorts), 3 days a week

Visual style: polished modern anime illustration (painted with Z-Image Turbo), characters who speak to each other, camera moves and lip movement. It must feel like a real animated story, not a charts-and-text explainer.

## Status

The studio is built and runs by itself (Stages 0-9). How it all fits together: **`docs/SYSTEM_MAP.md`**.
How to run it from your phone: `docs/OWNER_GUIDE.md`. Early experiments are in `archive/`.

## For Claude Code: start here

1. Read `PROJECT_BRIEF.md` fully before writing any code. It is the single source of truth.
2. Start with Stage 0 and report the real results before building anything else.
3. Where `PROJECT_BRIEF.md` section 18 conflicts with an earlier section, section 18 wins.
4. Explain every step to the owner in simple words. The owner is not a programmer.

## Rules that never change

- Budget is zero. Never activate or sign up for a paid service without the owner's written permission.
- Never put API keys, tokens or passwords in code, commits, logs or chat. Use GitHub Secrets or a git-ignored `.env` file.
- Only use assets with licences that allow commercial use, and record each one in `assets/LICENSES.csv`.
- No unverified facts in any video.
- Do not claim a stage is finished until it has been run and tested for real.

## Accounts the owner will provide

GitHub (public repo), Gemini API key, Groq API key, OpenRouter API key, Telegram bot token, Kaggle account, Cloudflare account (free), YouTube channel with a Google Cloud project (YouTube Data API).

All keys go into GitHub Secrets.

## Documentation (to be written by Claude Code)

- `docs/INSTALL.md`
- `docs/DEPLOY.md`
- `docs/COSTS.md`
- `docs/TROUBLESHOOTING.md`
- `docs/QUALITY_CHECKLIST.md`

> **Current status, decisions and roadmap:** see [docs/STATUS_AND_ROADMAP.md](docs/STATUS_AND_ROADMAP.md). Read it first in any new chat.
