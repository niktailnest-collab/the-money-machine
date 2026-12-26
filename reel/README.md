# The story engine

Turns a finished script and its recorded narrator into the film, its Short and three thumbnails. Everything is drawn in a
browser, frame by frame, on GitHub's free machines: no GPU is needed, so a film takes minutes and never waits for Kaggle.

**Why it exists.** The desk-room engine (`identity/`, `studio/doc_cut.py`) could show eight kinds of picture in one room, so
every film would have looked like the first one, and each needed 6 to 10 GPU hours. Here every *idea* has its own picture, and
every *film* has its own colour, ground, texture, mark and corners.

| File | What it does |
|---|---|
| `vocabulary.json` | the kinds of picture the director may order: when to use each, what it takes, an example |
| `scenes.js`, `scenes2.js` | draws them. Each part appears at the word that names it |
| `kit.js`, `stage.html` | the stage: time, light, changes between shots, source strip, captions, layout check (`R.inspect`) |
| `direct.py` | the director: a free AI plans chapter by chapter, code checks every choice, plain rules take over where it fails |
| `film.py` | plan + voice -> `film.json` (every shot with times, words, pictures) |
| `render.py` | draws it with several browsers at once; `--stills all` for a quick look, `--check` for the layout check |
| `sound.py` | narrator, score by chapter, a sound for what is seen to happen; -14 LUFS |
| `try_all.py` | draws every picture in every mode, wide and tall, and looks it over: run it after changing a scene |
| `make.py` | all of it with one command, measured at the end, `report.json` |

Run it on GitHub: `episodes/REEL`: line 1 the film's slug; line 2 `ai` (a free AI directs), `plan` (use the plan that is there) or
`ai trial` (try-out beside the existing plan); line 3 `film` when the conductor waits for it. By hand:
`python reel/make.py <slug> ASSETS PICTURES OUT --how plan`.

## What always stays the same
The narrator, the typeface (Mona Sans), the source strip and its place, loudness, the accuracy rules.

## What the checks refuse
- (in every plan, also one made by a person) a figure that is neither spoken in the line nor in the line's own source
- a cue that isn't spoken; a quote that isn't word for word
- a source strip under a made picture (it is no evidence)
- the same kind of picture twice within three; a picture that stays empty for more than 2.4 s
- a look too close to one of the last two films (`data/reel_worlds.json`)
- words cut off, on top of other words, too small, or too pale to read; stretches of more than a second with nothing to see: that shot is made plainer and laid out again

## A new kind of picture
Add `S.name = (cx, a) => {...}` to `scenes2.js` and its entry to `vocabulary.json`; `tests/test_reel.py` checks that they match.
`cx.at("word", fallback)` gives the moment of a word, `cx.beats(items)` one moment per item, `cx.sfx(name, t, dB)` a sound.

## Borrowed ideas and parts (all free for commercial use)
GSAP 3.15 (standard no-charge licence), Mona Sans and Geist Mono (OFL). Motion rules (arrive slowly, leave quickly, let a landed
title stand still, 3 to 5 kinds of transition) learned from HeyGen's HyperFrames guides (Apache-2.0); "sounds are physical, never
little tunes" from atomcut/soundexpert (MIT). Words and code here are our own.

House score `music/*.ogg`: made with ACE-Step 1.5 (MIT) for the first film; used only when a film has none of its own.
