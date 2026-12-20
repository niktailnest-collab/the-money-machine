# Long-video rebuild plan (15 Dec 2026)

Owner direction (15 Dec 2026): long videos only for now. They must be legit: long, informative, fun to listen to,
real info on the journey and exactly how it was done, current, with good looks and good voices, and above all a
great script. (History - for the current design see OWNER_GUIDE.md and SYSTEM_MAP.md; since 19 Dec 2026 each
film's Short has its own script and the extra clip Shorts are off for drawn films.) Shorts: one trailer per film; one extra Short only after release if viewers' data and the AI agree it
is truly the best moment (done: `shorts_plan.py peak`, `shorts_peak.yml`). AI-tool Shorts paused.

Owner, 15 Dec 2026 (later): fully automatic until the finished film. The owner only gets a Telegram link when a film
is ready, watches it, picks the thumbnail, and approves / asks for a remake / says no. No script or cast review:
the studio's own checks decide (script rewritten up to 3 times, else stopped; faces picked by a vision judge, voices
by the cast job's ranking). Telegram only sends finished work, uploads and real problems (`say()` filter).
`data/settings.json` "owner_reviews": "all" brings the old reviews back. So the script checks must be strong enough
to ship without a human reading the script: that is the core of Phase 2.

Four reviews were run (script-craft research, script-pipeline audit, visuals/audio audit, free-AI capacity). Both
long videos (typingmind, photo-ai) are stopped until the rebuild is done; their research is redone from scratch.

## What the reviews found (short)

**Research is the root problem.** TypingMind: 489 claims from 30 pages, 95% from AI-written content-farm
aggregator sites, 1 primary page, 0 first-person quotes, 34% undated; farms copy each other so they look
"corroborated"; a year counted as corroboration; build time appears as 1 day / 36 h / 48 h / 72 h / a weekend and the
outline picked the farm's number. Process info is atomised (no order, tool->purpose, duration, result).

**The script writer produces notes, not a film.** `sub` held research notes; claims read aloud; facts invented from
outline "scene ideas"; a false fact copied from the format example (which is the TypingMind story itself);
chronology broken; the core "how they built it" chapter was 1 line; 2 chapters had no beats; flat reaction-only
dialogue; a viewer question at the end of almost every chapter; Chinese text leaked in; number-speech bugs
("UStwenty", "neightn"). Pipeline bugs: compact_claims dropped all background/quote claims; best-version selection
preferred near-empty chapters; reasoning tokens likely truncate JSON; chapters don't know the rest of the film;
fact_gate checked almost nothing; editors almost never ran and only returned problem lists.

**Craft standard (playbook).** Cold open in a real scene with a date and a number; the title's promise by 1:00; one
main question answered at the end; but/therefore causality; a new problem every ~2.5 min; a midpoint jolt; exact
tools with versions and prices "as of"; a real setback with its cost; verified before/after (including what got
worse); a dated present-day section; ending callback to the cold open; dialogue 15-35% of words, each line showing a
want, fear or decision; no AI clichés; nothing aimed at the viewer as instruction. Monetization: avoid templated
storylines and "minimal narrative"; label dramatized scenes; never put advice or opinions in a real person's mouth
they didn't express; narrator is a storyteller, not an expert; accurate titles.

**Looks and sound feel cheap.** Slideshow pacing (27 stills over 6 min, same medium shot, 7.5 s average); soft
upscaled line art; letterbox bars cut heads; generic style prompt; Z-Image Turbo takes nearly identical; character
consistency is text-only; barely-moving centred camera; off-model lip pout; mushy dissolves; hard-to-read italic
captions timed by word count; synthetic sine-wave music and white-noise ambience; flattened, muffled voices; casting
picks bland mid-pitch voices. Bugs: lip-sync target lookup (prefix collision/crash), call-panel face crop, redo shots
never repainted, recap card overflow, double video encode, very slow ducking filter.

**Free AI capacity (Dec 2026).** Gemini free tier: no Pro model; Flash about 20 requests/day; Flash-Lite about
500/day; free-tier data may be used for training (send only public research). Groq: about 100 requests/day per model,
8k tokens/min. OpenRouter free: 50/day total. GitHub Models retired (Jul 2026); Cerebras now needs a card; NVIDIA's
trial forbids distributing outputs; Hugging Face free = $0. Best $0 writing engine: an Apache-2.0 open model on the
Kaggle GPUs (Qwen3.8-27B or Gemma 4 31B, Q4 GGUF, llama.cpp over 2x T4, about 6-12 tokens/s): no daily cap, private,
commercial use allowed.

## The rebuild, in order

### Phase 1 - Research that can carry an exact "how they did it" story
1. Primary sources first: the person's own site/blog/newsletter archive, their posts and HN comments (by username),
   Indie Hackers / podcast transcripts, interview video transcripts; tier pages BEFORE reading; block content farms,
   /compare/ pages and pages about other founders; skip or translate non-English.
2. Richer claim schema: speaker, page date, phase, tool + purpose, result, order, verbatim first-person quotes.
3. Ledger stage: dedupe, conflict groups (primary > reputable > aggregator), real corroboration (ignore years and
   small numbers), then one "process sheet" per life phase (ordered steps, tools, cost, time, result, setbacks,
   quotes, all with claim ids).
4. Coverage gate before writing: the before-state, a dated revenue series, the build steps with tools, at least one
   setback with its cost, at least 5 primary quotes, a dated present-day status. Otherwise research more.

### Phase 2 - The writer
1. Writing engine: Kaggle-hosted open model (no daily limit) for drafting; Gemini Flash for the story spine and the
   critique; Groq / Flash-Lite for extraction. Reasoning budgets and temperatures set per job; truncation logged.
2. Story spine from the process sheets, following the episode template (cold open ... present day ... callback), one
   main question, chapter goals, a voice sheet per character (role, want, speech habits; the friend is the sceptic who
   asks "how exactly / what did it cost / why that tool").
3. Two-stage chapters: a plain screenplay first (speaker: line [claim ids]), then beats/shots/moods. One `line` field
   (what is said = what is shown), numbers spoken by code. Story-so-far ledger (facts already told, last exchange,
   next chapter's goal); a fact is told once.
4. Checks in code: banned AI phrases/patterns, viewer questions and instructions, non-English text, duplicates,
   chronology vs chapter period, numbers vs cited claims, dialogue share, scene count, loops opened/closed, a setback
   with a cost, dated present day. Best-version selection never prefers an emptier chapter.
5. Editor that rewrites: rubric scoring (8 dimensions, publish only at 7.5+ average, none below 6, policy 10) and line
   patches by id, applied and re-checked; a final film-level pass for continuity and the cold-open callback.
6. Dramatized dialogue labelled on screen; nothing put in a real person's mouth they didn't say or mean.
7. Replace the format example with a neutral fictional sample.

### Phase 3 - Looks
Shot grammar (wide / medium / close / insert / reaction, 2-4 shots per beat, ~3-4 s average, 50-70 stills);
anime upscaler (Real-ESRGAN anime, BSD-3) for crisp lines; long specific art-direction prompts with a colour script
and lens/angle words varied per take; locked character sheets + face-similarity check; thinner bars and a headroom
check; camera aimed at faces with depth of field; hard cuts and J-cuts; Poppins captions timed to the spoken words;
fix the renderer bugs above.

### Phase 4 - Sound
Real music (curated no-attribution library tracks or real soundfonts), CC0 ambience and foley, voice chain fixes
(proper resampling, enhancement, emotion-aware loudness, two-pass loudnorm, phone colour for calls), emotion
references per character, casting that keeps characters distinct.

### Phase 5 - Prove it
Rebuild TypingMind end to end on the new pipeline; review the script against the rubric before any GPU time; then
the film. Pieter Levels (Photo AI) next.

## Status (16 Dec 2026)
Done:
- Research v2 (`studio/research.py`): TypingMind test = 24 pages (16 primary: his newsletter archive incl. yearly
  recaps, "first million", 2025-2026 updates, TypingMind changelog, his HN history), 306 facts (222 primary,
  146 in his own words), process sheets for 8 phases, coverage gate passed. Content farms blocked; Google-grounded
  discovery has a plain-search fallback (the free Gemini allowance often can't do grounding).
- Writing engine test on Kaggle 2x T4 (`archive/kaggle/llmbench`): Gemma 4 31B wrote the best scene (format kept, real
  scepticism, process in dialogue) at ~11 tokens/s; Qwen3 30B-A3B is 7x faster and fine for structured work;
  Qwen3.8 27B and Gemma 4 26B returned nothing with thinking on (now off).
- Screenwriter v2 (`studio/screenwriter.py`): spine -> screenplay chapters with code checks and rewrites -> rubric
  judge (different model family, online) with line patches -> shot layout (2-3 shots per beat, 40-80-word art
  direction). Drafts run on Kaggle (`kaggle/write`), judging on GitHub (`--judge-only`); conductor steps
  draft -> judge.
- Owner sees only finished films; Telegram filtered to finished work and real problems; film autopilot (off until
  the rebuild is proven).
- Looks/sound so far: cuts on line starts, talking mouth on the visible shot, anime upscaler (Real-ESRGAN anime,
  BSD-3), thin bars, readable subtitles, concrete style text, proper voice resampling and levels, two-pass loudness,
  no double encode, BiRefNet thumbnail cut-outs.
In progress: TypingMind script on Kaggle; ACE-Step 1.5 (MIT) music test on Kaggle.
Next: judge + review the TypingMind script; music in the film; CC0 ambience/foley; voice emotion references;
character face-similarity check; caption timing from Whisper words; then the full TypingMind film.
