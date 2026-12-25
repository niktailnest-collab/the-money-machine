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

Rules learned the hard way
- No licensed clip is used unless it matches the room. None matching means none.
- Compose a clear place for a statement; never dim a picture to make words readable.
- A named real person next to an AI scene needs a label that says it is not them.
- One voice performance per film: all lines in one request, never line by line.
- Gemini 3.8 Flash TTS is free for 10 requests a day; a film needs 1 or 2.
