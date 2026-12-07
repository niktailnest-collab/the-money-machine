# Stage 0: feasibility test

A 30-second test scene to answer one question before anything else is built:
**can this look good, for free, on GitHub's free computers?**

What it makes (all in code, no paid services, no downloaded art):

- **Version A**: original 2D characters (drawn in code) acting inside 3D sets
  rendered once by Blender as layered "plates", with camera moves, parallax,
  expressions, blinks, lip sync, voice, music and captions.
- **Version B**: the same scene with simple 3D cartoon characters rendered by
  Blender together with the set (same lights and outlines, simpler faces).
- **Consistency test**: the same character in three different sets.
- **Report**: real render times measured on GitHub's free computers.

Run it: push a change to `stage0/` or start "Stage 0 feasibility test" in the
Actions tab. Results appear as a release called `stage0-run-N`.

Files: `env_build.py` (3D sets), `character.py` (2D character rig),
`scene_spec.py` (script, cast, shots, acting), `voice.py` (Kokoro + Rhubarb),
`render_scene.py` (animation + compositing + captions), `audio_mix.py`
(original music, effects, mix), `version_b.py` (3D characters), `report.py`.
Every asset and tool licence is in `LICENSES.csv`.
