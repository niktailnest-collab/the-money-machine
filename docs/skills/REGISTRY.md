# Skills from the outside: what was looked at, what was chosen

Tool: Vercel's Skills CLI 1.12.2 (`npx skills`), read and tried on 26 Dec 2026. Its search service (skills.sh) can't be reached from
the build machine, so the list came from the skills.sh pages, web search, and reading each repository itself.

**Important:** a skill only works while Claude Code is used. The studio has to run without it. So a skill can help a person who
works on the studio; what the studio itself needs has to be written into its own code and guides.

## Installed (owner's yes, 26 Dec 2026), in `.claude/skills/`
| Skill | Revision | Licence | Why this one | Scripts: what they touch | Tested on our own film |
|---|---|---|---|---|---|
| fact-check (conorbronsdon/fact-check) | 57356a7a73b0 | MIT | tries to *refute* each claim, tells "self-reported" from "verified" | plain Python, no network, no keys | own 153 tests pass. Its claim finder found only 6 sentences in the Base44 script: it misses amounts written as words, as our narrator's scripts have them. Use its method, not that list |
| soundexpert (atomcut/soundexpert) | f08dfeb1cb01 | MIT | sound for what is seen, own physical sounds, loudness check | Python and ffmpeg, no network, no keys | own 34 tests pass. Film -14.2 LUFS, Short -14.0, peaks -1.3 dB: inside YouTube's target |
| yt-package (Jakeschincariol/youtube-agent-skill) | a2feb2104981 | MIT | judges title and thumbnail as a pair | plain Python, no network, no keys | thumbnail 1 repeats the title (80/100); "He built it alone" adds to it (98/100). Its score is a rule of thumb, not a forecast of clicks |
| yt-retention (same) | a2feb2104981 | MIT | reads a retention export, names the drops | plain Python, no network, no keys | starts; not used yet, there is no retention export with enough views |

### Built into the studio itself (26 Dec 2026, owner's wish): `tools/yt_agent/`
The same youtube-agent-skill (revision a2feb2104981, MIT), but as plain Python that needs no Claude: six tools, eight prompt templates for any
OpenAI-compatible service, and a test (`python -m tools.yt_agent.pipeline test`, also run on every push).
Tried on our own scripts before it was given any say:
- **used**: `title` (title and thumbnail as a pair; every film), YouTube's chapter rules (built into `studio/describe.py`)
- **callable, not used for decisions**: `hook` gave our strongest opening and a weak one the same 34 points and clickbait 75; `retention` and `swipe`
  wait for enough views (the studio's own `analytics.py` and `trends.py` do that work today); `deadair` (our narrator is read back already), `chapters`
- **left out**: yt-audit, yt-plan, yt-comment: they interview a person or need one to answer

How: the installer can't fetch one exact revision by itself, so each repository was checked out at the revision above and installed
from there: `npx skills@1.12.2 add <checked-out folder> -s <name> -a claude-code --copy -p -y`. `skills-lock.json` therefore names local
folders; the revisions in this table are the ones that count. Never update without reading the difference first.
Take out again: `npx skills remove <name>`. Licences: `docs/skills/licences/`.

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
