# Stage 0 report: feasibility test (closed 11 Dec 2026)

**Question Stage 0 had to answer:** can Money & Machines make good-looking, story-driven animated videos for $0, on free cloud computers?

**Answer: yes**, but not with the method the brief first described. The owner approved the result (One Laptop v3, 10 Dec: "way better than the previous ones"), and on 11 Dec he locked the format and said to move on.

## What was tried, and what happened

| Try | What it was | Result |
|---|---|---|
| A. Code-drawn 2D characters in Blender 3D sets (`stage0/`, the brief's original plan) | Original SVG-style characters, Kokoro voices, captions, run on GitHub's free CPUs | Works and is free, but looked too simple. Set aside. |
| B. Simple 3D cartoon characters in Blender (`stage0/version_b.py`) | Same scene with 3D characters | Consistent lighting, but faces too simple. Set aside. |
| Style board (`style_board/`, 12 looks) | Owner compared styles | Owner picked **cinematic anime**. |
| AI motion clips (LTX-Video, `kaggle/action_test`) | Moving video from a picture | Faces and hands warp. Not used for people. |
| Episode 1 "One Laptop" v1 | Anime pictures + narration + head movement | Owner: "so bad". Faces turned into "monsters" when heads moved, one shot had two arms, the narration was a summary. |
| **One Laptop v2 → v3.1 (approved)** | Anime stills (SDXL on Kaggle's free GPU) with camera moves, depth parallax and light; characters speak (calls as split screen); only mouths and blinks move; Chatterbox voices checked by Whisper | v2 much better; v3 "way better"; v3.1 tightened pauses. **Format locked.** |
| Shorts batch 1 | Trailer cut from the long video + an AI-tool Short | Delivered 11 Dec. |

## Real numbers (all $0)

| Step | Where it runs | Time |
|---|---|---|
| Pictures (about 40 shots × 4 takes) + all voice lines (3 takes each, checked by Whisper) | Kaggle free GPU (2× T4) | about 1–2 GPU hours per long video; about 0.5 h per Short. Kaggle's queue can add 1–3 hours of waiting. |
| Talking faces, editing, music, mix, captions | GitHub Actions free CPU (public repo) | about 30–60 minutes per long video; about 20–40 minutes per Short |
| Consistency (same character across scenes) | IP-Adapter face reference from `char_bank/` | Pieter and Sanne stayed recognisable across 39 scenes |

## Brief requirements for Stage 0, checked honestly

- 30-second scene, two characters talking, expressions, camera move, narration, captions: **done** (exceeded: a 4:55 film and two Shorts).
- Real render time measured: **done** (table above).
- Consistency test: **done**, through the face reference in every scene of One Laptop.
- Look judged honestly with the owner: **done**, over four rounds of feedback.

## Where the result differs from the brief (owner decisions)

1. **Look:** cinematic anime stills instead of code-drawn 2D characters in Blender sets (brief §3, §6D, §16). Chosen by the owner from the style board.
2. **Voices:** Chatterbox (MIT) cloning invented voices made by Dia 1.6B (Apache-2.0), instead of Kokoro or Piper. Kokoro sounded flat.
3. **Rendering:** pictures need Kaggle's GPU; GitHub's CPU does the rest. The brief's Blender plate system is not used.
4. **Real people:** the brief (§14) says never to make cartoon versions of real CEOs. Our founders are shown as **generic anime characters that do not copy their real faces**, with a dramatisation note in every description. This needs the owner's explicit OK (see Stage 1, decision D1).

## What is still weak (carried into later stages)

- Lip movement is subtle; a livelier mouth is a planned upgrade.
- No automatic quality gates yet (facts ledger, licence ledger, flash and loudness checks). Today these are done by hand.
- Kaggle's queue time is unpredictable.
