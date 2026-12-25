# Style lab (branch only)

Five looks on the same 17 seconds of narration, then one film that mixes them (25 Dec 2026). The live studio is unchanged.

| Look | How | Measured cost |
| --- | --- | --- |
| 1 Inside the business | `modern/` | about 3 min on 2 CPU cores for 57 s |
| 2 Counted money | `blender/till.py` (Blender Cycles, `pip install bpy`), `kaggle/three` | 642 frames at 1080p in 52 min on two free T4s; token physics is simulated once (`--sim`) |
| 3 Words in the world | `world_type.py`: feature tracking, ISNet cut-out so words sit behind people | about 2.5 s per cut-out frame on CPU |
| 4 Paper cut | `cutout.py` + the `collage` scene in `modern/kit/kit.js` | about 1 min per 17 s, plus 2 GPU min per painted piece |
| 5 Painted cinema | `kaggle/paint` (Z-Image Turbo, Depth Anything V2 Small) + `parallax.py` | about 1 min CPU per shot, plus 2 GPU min per picture |

Rule for 2: money is counted, never decorated. One token stands for a fixed sum and the number of tokens is exact.

`studio/director.py` picks a look per beat and checks the plan; `studio/media.py` finds licensed media and keeps `data/licences.json`. Tests: `tests/test_director.py`.

Not built yet: turning the director's plan into finished scenes by itself. The boards in `boards/` were laid out by hand.
Not solved: the Pixabay key was not found under 34 likely secret names, so the live search is untested. The two extra AI video shots in `kaggle/paint` did not start.
