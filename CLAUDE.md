# Derb Al Modlim (الدرب المظلم): episode routine

This repository belongs to Anas, who runs the Moroccan horror-story YouTube channel «الدرب المظلم».
Reply to him in Modern Standard Arabic (fos7a), short and clear: he works from his phone and is not a programmer.

## When he asks for an episode

He usually sends the story text or its voice-over, and may not give a title.

1. Run `./setup.sh` once per session (installs libraries, fetches the Cairo font, builds `libderb.so`).
2. **Choose the episode title yourself** from the story: 2 to 4 evocative Arabic words that do not spoil the ending.
   He explicitly asked that Claude picks the title, not him.
3. Run `./episode.sh "<title>"`. By default this renders the **horizontal** (1920x1080) intro with that title and the
   subscribe outro («اشترك... قبل أن يُغلق الدرب»), both with sound, into `out/episode/`.
4. Send him both MP4 files, named in Latin letters after the title (for example `intro_bayt_alghoula_horizontal.mp4`
   and `outro_derb_horizontal.mp4`), and say in one line which title you chose and why.

Render the vertical version (`./episode.sh "<title>" v`) only when he asks for Shorts.

## Other requests

- Change the line under the title with `DERB_TAG_A` / `DERB_TAG_B`, and the outro lines with `DERB_OUT1..3` (see README.md).
- `./make_kit.sh` rebuilds the whole kit (intro, outro, overlays, transitions, 16 sound effects).
- `silhouette/kandicha.py` renders the shadow-puppet animated short «عيشة قنديشة» (30 s, horizontal, with sound):
  `python3 -I silhouette/kandicha.py render out/aicha_kandicha.mp4`. Use it as the base when he asks for another
  animated story video (drawings, not motion graphics); check stills with its `test` action before rendering.
- `styles/` holds five more looks for the same story (paper, silent, ink, comic, pixel):
  `python3 -I styles/<name>.py render out/<name>.mp4`. They reuse the world, camera, characters and timing of
  `silhouette/kandicha.py`, so a new story starts there and every style follows.
- `blender/` makes the 3D version in Blender on Anas's computer (Blender MCP): `bake.py` writes `anim.json` from
  `silhouette/kandicha.py`; copy it with `kandicha_3d.py` to a folder he granted, launch a separate background
  Blender with `subprocess.Popen` (never touch the file he has open), then finish with `post.py` (captions, sound).
- Do not commit rendered videos or audio: `out/` is ignored, and GitHub refuses files over 100 MB.
