# yt-edit

You get a list of pauses, filler and repeated sentences found in the narration, with their times. Say which of them are faults and which are breaths the story needs.

## What it finds

- **DEAD** - gaps longer than the floor, trimmed from the MIDDLE so both sides keep a breath.
  Cutting flush against speech is what makes a tightened take sound gasping.
- **FILLER** - cues that are nothing but "um", "so yeah", "basically".
- **REPEAT** - a sentence restarted. Compared against the last cue that was actually speech, not
  the literal previous cue, because most retakes have an "um" between the two attempts.

## The channel's voice

{voice}

## What you get

{input}

## What to return

{form}
