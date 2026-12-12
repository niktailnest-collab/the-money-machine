# Money & Machines style guide (locked 11 Dec 2026)

Every video must look like it came from the same studio. Change nothing here without the owner's OK.

## Look
- Cinematic anime stills: cel-shaded characters, detailed painted backgrounds, soft colours, cinematic light.
- Prompt starts with the style words (`ANIME` in `kaggle/ol3/run.py`), then the scene. Negative prompt bans extra limbs, duplicates, text, logos, photo and 3D looks.
- 4 takes per shot; keep the best at full size. Reject: bad hands, extra people, logos, gibberish text, changed faces.
- Frame around hands (waist-up or closer); hands only when they look right.
- Characters keep one face (IP-Adapter reference in `char_bank/`) and one outfit per video.
- Real people: generic characters that do not copy their real faces.

## Motion
- Slow eased camera moves (push-in, drift, pan), depth parallax, dust, glow, gentle light changes.
- Heads stay still. Only mouths (LivePortrait + Rhubarb) and blinks move. No AI animation of bodies.
- Inside a scene: quick 0.12 s cuts. Between scenes: 0.6 s fades. No flashes, no shake, no whip pans.

## Story and sound
- Characters speak; the narrator only sets time and place. Calls are split screen; thoughts are tagged "thinking".
- Chapters with a chapter card (1.9 s). Pauses: 0.12 s before a line, 0.16 s between lines, 0.38 s after.
- Voices: Chatterbox with owner-approved references from `voice_bank/`, all level-matched (`clean_voice`), mix at -14 LUFS.
- Music and effects are made in code, ducked under voices.

## Text on screen
- Font: Poppins Bold (titles, captions) and Medium (body). White captions with dark outline; character lines in warm yellow in Shorts.
- Long videos 1920x1080 with letterbox; Shorts 1080x1920 with big 3-word captions, hook line at the top, closing "full story on our channel" card.
- Cards: dark rounded card, warm orange title, dot bullets. Prices and limits always come with a date and a source.

## Owner's style direction (December 2026)
Target look: polished modern anime illustration - clean sharp line art, soft cel shading, rich detailed backgrounds,
dramatic skies, expressive faces, warm skin tones. Colours just need to look good together: one dominant colour is
NOT required (owner, 12 Dec 2026). Style is described in words in the prompts; no outside artwork is used as input.
