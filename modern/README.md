# Modern look: "inside the business" (proposal, branch only)

Not live. The studio on `main` is unchanged until the owner approves this look.

Every film moves between three layers:

- **Life**: modern, daylight scenes of people at work (AI-painted scenes or stock, always labelled, never presented as the real founder).
- **Screens**: the real product and real reporting, captured as a visitor sees them, with the marker landing on the spoken words.
- **The system**: the business as a 3D model: customers, the company, the AI models it pays, and what is left over.

A strip along the bottom keeps score: date, team, money, source. Old figures always carry their date.

## Files

| Path | What it is |
| --- | --- |
| `kit/kit.js`, `kit/kit.css` | Scene library: film, prompt, split, model, press, growth, quote, title, score strip |
| `kit/system3d.html`, `kit/thumb3d.html`, `film3d.py` | 3D business model and thumbnail scene, filmed frame by frame in Chrome |
| `fetch/` | Voice (Qwen3-TTS), stock clips and page capture for the sample |
| `kaggle/run.py` | AI stills (Z-Image Turbo) and motion (Wan 2.2 5B) on Kaggle's free GPUs |
| `boards_base44.json` | The Base44 sample as a shot list |

Build: `HYPERFRAMES="<cli>" python3 documentary/build.py modern/boards_base44.json WORK --render`

`documentary/` holds the first, archive-film look, which the owner turned down on 24 Dec 2026. Only its `build.py` is still used.

## Known limits

- AI motion works on a free T4 at 1280x704 but is slow: 44 minutes for one 3.4 s shot. The faster model (FastWan) ended without producing a clip; the cause is not known yet.
- Stock video needs a free Pexels key; Mixkit blocks bulk requests.
- Some sites refuse automated visitors. They are skipped, never worked around.
- Page captures, stock picks and the shot list were chosen by hand for the sample. The director step that does this automatically isn't built.
