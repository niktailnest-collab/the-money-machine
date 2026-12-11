# How a video is made (Stage 2 pipeline, Dec 2026)

Everything about one video lives in **one file**: `episodes/<slug>/storyboard.json`.
The format is described at the top of `studio/storyboard.py`. Example: `episodes/the-weekend-app/`.

## The steps
1. **Storyboard.** Write `episodes/<slug>/storyboard.json` (cast, shots, lines, beats, recap, trailer).
   Check it: `python studio/storyboard.py <slug>`. It lists problems in plain words, or says OK.
2. **New characters (only when needed).** Run the casting job, let the owner pick, then save the face to `char_bank/`
   and the voice to `voice_bank/` (see `voice_bank/README.md`).
3. **Pictures and voices (Kaggle GPU, about 1 hour).** Write in `kaggle/RUN`:
   ```
   film
   <slug>
   ```
   and push. The storyboard is checked first; nothing runs on the GPU if it has problems.
   Result: GitHub release `kaggle-film-<slug>-N` (4 takes per shot, 3 takes per line).
   To redo only some lines or shots, add line 3 (lines, e.g. `E05,E12`) and/or line 4 (shots, or `none`).
4. **Pick the takes.** Look at every take at full size (see `docs/QUALITY_CHECKLIST.md`) and write
   `episodes/<slug>/pick.json`: `{"shot": {"take": 2}}`, plus `"face": [x, y, w, h]` for faces MediaPipe misses.
5. **Cut (GitHub, about 1 hour).** Write in `episodes/CUT`:
   ```
   <slug>
   <kaggle release tag>
   ```
   and push. Result: release `film-<slug>-N` with the film, a no-text copy, the timeline, the mix and the trailer Short.
6. **Owner review**, fixes (step 3 with line 3/4, then step 5 again), description, upload.

## Where things are
| Folder | What |
|---|---|
| `episodes/` | one folder per video: storyboard, picks, fixed voice takes (`voice_fix/`) |
| `studio/` | the shared pipeline: storyboard checker, film cutter, trailer cutter |
| `kaggle/film/` | the shared GPU job |
| `story_test/` | the editing building blocks (camera, effects, talking faces, sound) and earlier one-off tests |
| `char_bank/`, `voice_bank/` | owner-approved faces and voices |
| `style/style_guide.md` | the locked look |
| `assets/LICENSES.csv` | licence of every model, tool, font and asset |
