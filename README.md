# Money & Machines

An automated, cloud-run animated YouTube studio for the channel **Money & Machines**.

The channel makes:

- **Business documentaries:** real, sourced stories about how companies and people built money-making businesses.
- **AI tool coverage:** new AI tools and major updates, but only real and good ones.

Planned output:

- 5 YouTube Shorts per week
- 2 long documentaries per month

Visual style: hybrid animation, with expressive original 2D characters acting inside rich 3D-style environments. It must feel like a real animated story, not a charts-and-text explainer.

## Status

**Stage 0 (feasibility) is closed** (11 Dec 2026): the anime-stills format was approved and locked, see `docs/STAGE0_REPORT.md`. **Stage 1 (plan)** is drafted in `docs/STAGE1_PLAN.md` and waits for the owner's decisions.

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
