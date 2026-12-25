# The channel's look, as a machine can check it

One place, one light. Every film happens at one oak desk under one window; every tool delivers into that room.

| File | What it does |
|---|---|
| `identity.json` | The standard: light, colour, type, camera, cutting, sound, honesty |
| `finish.py` | Every shot leaves through this: same exposure target, film curve, grain |
| `edit.py SEQ.json OUT.mp4 [--reuse]` | Joins shots, sets words and labels, mixes voice, music and sounds |
| `gate.py OUT.mp4 OUT_work/edit.json` | Measures the cut as one film: PASS or NOT READY with reasons |
| `critic.py FILM.mp4 OUT.json` | A reviewer model watches and listens with no background (push `review/film.mp4`) |
| `sequence.json` | The approved-for-review sample sequence |

A film is finished only when the gate passes, the critic's findings are answered, and a person or the director has watched it whole.

Results, 25 Dec 2026: gate PASS. Reviewer (Gemini 3.8 Flash): one production 5 -> 7-8, polish 5-6 -> 8 between cuts 1 and 2; final cut judged only by the smaller 3.5 Flash-Lite (8-9), so not directly comparable.

Rules learned the hard way
- Whisper word times can be wrong around performed pauses: check the waveform before trimming (it nearly cost us the word "nothing").
- No licensed clip is used unless it matches the room. None matching means none.
- Compose a clear place for a statement; never dim a picture to make words readable.
- No "AI-generated" label on the picture, in films or Shorts (owner, 25 Dec 2026). YouTube's altered-content label and the description say it.
- Because of that, a real person's exact words never stand over an AI picture of a person: use the desk, a page or an empty room.
- The same people are never painted twice for one line: they come out as other people.
- A source over a real page stands on its own strip.
- One voice performance per film: all lines in one request, never line by line.
- Gemini 3.8 Flash TTS is free for 10 requests a day; a film needs 1 or 2.
