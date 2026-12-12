# Money & Machines: status, decisions and roadmap

_Read this first in any new chat. Last updated: 9 Dec 2026._

## 1. Decisions (from the owner)
- **Channel:** Money & Machines (repo name stays `the-money-machine`).
- **Look (locked 9 Dec 2026):** **Cinematic anime** as the main style (long videos and Shorts), with
  **paper-cut diorama** for special scenes (openings, chapter breaks, "how the business works").
  Chosen from a 12-style board (`style_board/`). Painted storybook and the motion-graphics look were tested and set aside.
- **Priority:** quality over quantity. Rough pace: about 2 long videos a month and 3 to 4 Shorts a week, flexible.
- **Voice (owner feedback):** the narrator must be friendly, energetic, with personality, ups and downs and hype,
  never the "clean AI explainer" tone. Characters' voices must fit their look and carry real emotion.
- **End goal:** a full animated feel, smooth and crafted. Strong storytelling, emotional voices, characters that move and act, talking faces, consistent characters, music and sound design. Viewers should never be pulled out of the story by obvious AI mistakes.
- **Long videos:** story documentaries about real people who used AI to build businesses and make money, told from start to finish. Narrator plus characters "speaking" their real, sourced quotes; real voices are never cloned; dramatised lines are labelled.
- **Shorts:** (1) best moments re-cut from long videos; (2) standalone Shorts on genuinely useful new AI tools or versions for making money or running a business. Tested, honest, no hype.
- **Budget:** $0 by default (free tools and licences that allow business use). Paid tools only with the owner's written OK.

## 2. What is proven (and where)
| Piece | How | Where |
|---|---|---|
| Painted scenes | SDXL base + SDXL-Lightning 8-step (+ IP-Adapter plus-face for consistency) | `story_test/paint.py`, `story_test/paint_v2.py`, `kaggle/*/run.py` |
| Living paintings | parallax, rain, embers, dust, glow, grade, grain, letterbox, subtitles | `story_test/animate.py` |
| Talking faces | LivePortrait driven by numbers (lip sync from Rhubarb, blinks, brows, head motion); **InsightFace removed**, MediaPipe used instead | `story_test/lp_talk.py`, `story_test/talk_v2.py` |
| Film staging | listener reactions, speaker from behind, close-ups only when the mouth is visible | `story_test/scene_v2.py` |
| Voices | Kokoro (Apache-2.0); clear but flat, emotional voices still needed | `story_test/*.py` |
| Shorts editing | vertical 1080x1920, punch-ins, flashes, word-by-word captions, whooshes | `story_test/short_action.py` |
| Motion clips | LTX-Video image-to-video, hard time limits | `kaggle/action_test/run.py` (result pending) |
| Kaggle GPU | repo secrets KAGGLE_USERNAME / KAGGLE_KEY; write a job name in `kaggle/RUN` to run it, or in `kaggle/FETCH` to fetch it; results come back as GitHub releases | `.github/workflows/kaggle_*.yml` |
| GitHub-only pipeline | paint + LivePortrait + assemble on free CPUs (slow but no queue) | `.github/workflows/talk_v2*.yml` |

Rejected or limited:
- Code-drawn 2D and 3D characters: too simple.
- Pixel-warp lip sync: looked pasted on.
- Inpainting mouths: barely changed the mouth.
- Wan 2.2 5B on a T4: far too slow.
- Wav2Lip: not allowed for business use.

## 3. Lessons learned
- Kaggle's queue can wait 1 to 4 hours. Run heavy jobs ahead of time, always with hard time limits (`signal.alarm`).
- GitHub runners have 16 GB of RAM. SDXL with IP-Adapter on CPU needs extra swap and the text encoders freed before painting.
- MediaPipe needs `libegl1 libgles2 libgl1` on Ubuntu runners.
- The prompt is cut after about 75 tokens, so style words go first.
- IP-Adapter copies whatever is in the reference picture (beard, background). Approve the reference portraits first.

## 4. What's still missing to reach "never feels AI"
**Story and script**
- A research and fact-check stage, with every claim sourced.
- Story structure: hook in the first 10 seconds, stakes, setbacks, turning point, payoff.
- An emotion map per scene that drives the voice, music, colour and pacing.

**Voice**
- Emotional voices allowed for business use (sad, excited, nervous, laughing, whispering), with breaths and natural pauses.
- One fixed voice per character, and a pronunciation list for names and brands.

**Sound**
- Sound effects for each action (footsteps, keyboard, doors, rain on windows, crowds).
- Layered background sound for each location.
- Music that follows the emotion and hits the big moments, then a proper mix and master.

**Visual consistency**
- A locked look for each character (small custom model trained on their approved look) and a wardrobe sheet.
- Each recurring location painted once and reused from different angles.
- A colour plan for each video.

**Motion and smoothness**
- AI motion clips for action, cleaned up so nothing flickers or morphs.
- Frame interpolation for smoother movement (RIFE, MIT licence).
- Upscaling for crisp 1080p or 4K (Real-ESRGAN, BSD licence).

**Editing**
- Varied shots (wide, medium, close-up, cutaways) and matching eyelines.
- Cuts where the sound leads into the next shot, and transitions with a reason.
- A pacing curve across the video.

**Removing AI giveaways**
- Automatic checks for bad hands, gibberish text, faces that change, mismatched light direction and plastic-looking skin.
- Reject and regenerate anything that fails. Real text (names, numbers, signs) is added in editing, never painted by the AI.

**Graphics**
- Painted-style maps, timelines, money counters and charts.

**Thumbnails and titles**
- A painted thumbnail system, with a few versions to test.

**Quality control**
- An automatic checklist, plus owner approval of the script, key frames and final cut.

**Rules and honesty**
- No cloned real voices; quotes are sourced; dramatisation is labelled.
- Music and asset licences are logged.
- YouTube's AI disclosure is set whenever real people are depicted realistically.
- Avoid looking like mass-produced "inauthentic content".

**Learning loop**
- YouTube Analytics (audience retention) feeds back into scripts and editing.

## 5. Next steps (in order, updated 9 Dec 2026)
1. Emotional voice test: Kokoro vs Chatterbox (MIT, emotion control) vs Dia (Apache-2.0, laughs and sighs). `kaggle/voice_test`.
2. Character lock for anime characters (custom model per character) and an anime face finder with a business-friendly licence (MediaPipe misses anime faces).
3. Fix unnatural actions such as typing hands: frame around hands, or use insert shots; make several takes and keep the best.
4. A 2 to 3 minute pilot on a real person's AI journey (anime plus paper-cut).

### Earlier plan (kept for reference)
1. Action test: LTX motion clips cut into a fast vertical Short (waiting in Kaggle's queue).
2. Emotional voice test: free voices allowed for business use, same lines, compared by ear.
3. Character lock: a custom model per main character.
4. Smoothness pass: frame interpolation, upscaling, automatic AI-giveaway checks.
5. Pilot long video (about 5 minutes): a real person's AI journey, fully sourced.
6. Pilot AI-tool Short.
7. Automation: Telegram approvals, scheduled builds, private upload, analytics loop.


## Ep 1 "One Laptop" (Pieter Levels / Photo AI) - first full video, Dec 2026
- Delivered: 2:48 1080p, release `ep1-cut-3` (male narrator). Script + fact check in the claude.ai doc "Money & Machines Ep 1 - One Laptop".
- Pipeline: `kaggle/ep1/run.py` (data: LINES, SHOTS; paints 2 takes/shot, depth, LTX clips, Chatterbox voices with Whisper check)
  -> releases `kaggle-ep1b-14` (pictures/clips) + `kaggle-ep1v-15` (voices) -> `story_test/ep1_pick.json` (takes, clean clip ranges,
  face boxes) -> `story_test/ep1.py` via `ep1_assemble.yml` (edit `story_test/ASSEMBLE_EP1`: tag, narr set, fast, voice tag).
- Lessons: Kaggle output download lists every file -> keep /kaggle/working small (delete venvs) or the API rate-limits (429) for hours;
  `kaggle/fetch_out.py` pages slowly. Chatterbox needs `setuptools<81` (watermarker). LTX: calm motion OK, ~40% of clips warp after
  2-3 s -> trim to clean range. Anime mouths need the direct jaw expression (lp_talk `jaw`, JAW=48).
- Still weak: prompts with unusual objects (giant phone) are ignored by SDXL-Lightning; hands typing; LivePortrait on 3/4 views.


## One Laptop v2 - the approved format (owner liked it, Dec 2026)
- Character-driven: calls (split screen), inner thoughts tagged "(thinking)", narrator only for hook, time jumps, ending.
- Stills only (SDXL base 30 steps + negative prompt + IP-Adapter face refs, 4 takes/shot, full-size review), camera
  moves + light effects; quick cuts inside a scene, soft fades between scenes. Talking = LivePortrait with the head
  held still (mouth + blinks only), each mouth shape drawn once and reused. Code: kaggle/ol2/run.py, story_test/ol2.py.
- Voices: Dia invents candidates per character, picked by pitch; Chatterbox speaks every line; Whisper checks words.
  Pitch alone cannot tell if a voice sounds right -> owner hears the top 3 and picks. Build an approved voice bank
  so each new story reuses approved voices by age/gender instead of re-casting.
- Every voice line is level-matched (same loudness), high-passed, lightly compressed, centred (story_test/ol2.py clean_voice).

## Story rules (owner, Dec 2026) - apply to every new script
- Show the journey in specifics: exactly which tools they used (names, versions), how they built it step by step,
  where they learned (courses, YouTube, books, communities), what it cost, how they got the first users.
  Viewers should leave knowing what to try. Only sourced facts; dramatised scenes labelled.
- Characters speak; narration short. Voices crystal clear, with emotion, age-appropriate, all equally loud.
- Next improvement: livelier lip/face movement.
- Tone rule (owner): we show what they did; we never tell viewers to copy it ("steal the steps", "your playbook",
  "you can do this too"). No advice framing, no get-rich promises. Recaps are past tense: "here's what he did".

## Shorts (batch 1, Dec 2026)
- Composer: `story_test/shorts.py`, workflow `shorts_assemble.yml` (trigger `story_test/ASSEMBLE_SHORTS`: line 1 Kaggle shorts release, line 2 long-cut release).
- Short A type = trailer cut from the long video's no-text copy (`clean_no_text.mp4`): narrator hook, best moments, call panels stacked vertically, "full story on our channel" card.
- Short B type = honest AI-tool short hosted by Sanne: vertical paintings, explainer cards, a "the catch" card with real pricing and limits, sources in the description, never sponsored framing.
- Pacing default for all videos: 0.16 s between lines in a scene (owner: longer pauses felt slow).
