# Skills from the outside: what was looked at, what was chosen

Tool: Vercel's Skills CLI 1.12.2 (`npx skills`), read and tried on 26 Dec 2026. Its search service (skills.sh) can't be reached from
the build machine, so the list came from the skills.sh pages, web search, and reading each repository itself.

**Important:** a skill only works while Claude Code is used. The studio has to run without it. So a skill can help a person who
works on the studio; what the studio itself needs has to be written into its own code and guides.

## Chosen, waiting for the owner's OK to install
Claude's safety check stops outside skills from being installed without the owner's own yes. The command, one line each:

| Skill | Revision read | Licence | Why this one | Scripts: what they touch | Test |
|---|---|---|---|---|---|
| fact-check (conorbronsdon/fact-check) | 57356a7 | MIT | tries to *refute* each claim, tells "self-reported" from "verified"; the others only confirm | plain Python, no network, no keys | not installed yet |
| soundexpert (atomcut/soundexpert) | f08dfeb | MIT | sound for what is seen, with its own physical sounds and loudness check; no paid service needed | Python and ffmpeg, no network, no keys | not installed yet |
| yt-package, yt-retention (Jakeschincariol/youtube-agent-skill) | a2feb21 | MIT | small, exact tools: title and thumbnail judged as a pair; reads a retention export | plain Python, no network, no keys | not installed yet |

    npx skills@1.12.2 add conorbronsdon/fact-check#57356a7 -s fact-check -a claude-code --copy -p
    npx skills@1.12.2 add atomcut/soundexpert#f08dfeb -s soundexpert -a claude-code --copy -p
    npx skills@1.12.2 add Jakeschincariol/youtube-agent-skill#a2feb21 -s yt-package -s yt-retention -a claude-code --copy -p

Take out again: `npx skills remove <name>`. Versions: `skills-lock.json`, written by the first command.

## Read and not taken
| Candidate | Why not |
|---|---|
| hyperframes (heygen-com, the most installed video skills) | very good motion guides, learned from (see `reel/README.md`). Not taken as a tool: it changes several times a day, sends usage notes to its maker, and our own 150-line renderer does the job with nothing to break |
| remotion-dev/skills | strong, free for us; but films as React code are harder for free AIs to write than our plain list of pictures, and its licence isn't open source |
| documentary-agent-skills (VUXXE) | archive film, red strings, vintage: exactly the look the owner turned down |
| claude-skills-journalism (jamditis) | solid, but newsroom work (records requests, interviews); its checking guide overlaps with fact-check |
| chakrit/fact-check, osint-skills | the first is about reviews and news claims, the second about locating photos |
| youtuber-skills (ravsau) | needs a channel login for its best parts; overlaps with what the studio measures itself |
| cinema-skills, vidmoat skills | written for filming with cameras and for editors with footage; a few rules on pace were useful |
| find-anything "god-level" editors, scenario-labs | promises without tools, or a paid service behind them |
