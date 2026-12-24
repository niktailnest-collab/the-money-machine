# Documentary engine (branch `documentary-engine`, not live)

> **Turned down by the owner on 24 Dec 2026.** The current proposal is in `modern/README.md`. Only `build.py` here is still used.

The story is printed by a machine onto green-bar accounting paper, intercut with labelled public-domain film.

- `kit.js` / `kit.css`: the scene library (footage, number, ledger, scale, machine, crowd, tape, split, plot, question, title). Data in, seekable motion out.
- `build.py`: board + narration + clips -> film. Times are written against spoken words (`"N03:investors+0.1"`). It stops if a word isn't spoken or a clip is shorter than its slot.
- `grade.sh`: turns archive film into the channel's ink-and-paper palette.
- `boards/base44_sample.json`: the 85 s sample; `..._licences.json`: source and licence of every archive shot.
- `fetch/`: narration takes (Chatterbox, checked by Whisper) and archive film, run by `doc_fetch.yml` when `fetch/FETCH` changes.

Render: `npm i hyperframes@0.10.68`, then `python documentary/build.py BOARD WORK --render` (about 4 s of work per second of film on 2 cores).

Rules: never put a real person's name over an actor or archive face; every figure shows its source; charts to scale; drawn product screens say "Illustration"; only archive items with a public-domain licence link.

Also on this branch: the story-checker fix (`studio/research.py`, `tests/test_story_gate.py`).
Still to build: the AI director (script -> board), archive library, two-source rule, six-machine rendering, quality checks, thumbnails and Shorts in this look.
