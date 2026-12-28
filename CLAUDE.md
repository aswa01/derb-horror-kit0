# Derb Al Modlim (الدرب المظلم): episode routine

This repository belongs to Anas, who runs the Moroccan horror-story YouTube channel «الدرب المظلم».
Reply to him in Modern Standard Arabic (fos7a), short and clear: he works from his phone and is not a programmer.

## Default since 22 December 2026: 3D with `studio3d/` (branch `horror-3d`)

Anas chose code-made 3D over the 2D looks. For every new episode use `studio3d/` (see `studio3d/README.md`): fixed 3D
intro (only the title changes) and outro, both made with `studio3d/brand.sh "<title>"` and joined to the story with
`studio3d/wrap.py`, story film in `studio3d/films/<slug>.js` copied from `addaqqa_athalitha.js`,
voice prepared with `voice3d.py`, then a 9:16 Short with `--v`. `studio/` (2D) stays for the phone app or on request.

## When he sends his voice recording and asks for the 2D version (never Blender)

He sends the recording (any audio format) and usually the story text. Make the whole episode with `studio/`:

1. Run `./setup.sh` once per session.
2. **Choose the title yourself** (rule below) and a Latin slug from it, e.g. `bir_alhouch`. Create `episodes/<slug>/` with
   `story.txt` (the exact text he read; if he sent only the audio, ask him for the text: captions and scenes need it),
   `title.txt` (the Arabic title) and his recording as `voice.<ext>`.
3. `python3 -I studio/episode.py stills episodes/<slug>` and look at `out/<slug>/stills.jpg` (one picture per shot).
   If a place, character or event is wrong, edit `episodes/<slug>/plan.json` (intents per shot: place, hero, target,
   with, events, shot; see `studio/plan.py`) and check again.
4. `python3 -I studio/episode.py build episodes/<slug>`: titled intro + story scenes synced to his voice with burned-in
   captions, effects and music + subscribe outro. About 2 minutes of rendering per minute of story: for long stories
   run it in the background with a log and poll until it ends, within the same turn.
5. `python3 -I studio/short.py episodes/<slug>` (9:16, under a minute) and `python3 -I studio/thumbnail.py episodes/<slug>`.
6. Send `<slug>_episode.mp4`, `<slug>_short.mp4`, `<slug>_thumbnail.jpg` and `subtitles.srt` from `out/<slug>/`,
   with one line on the title you chose. Other looks on request: `--style motion` (kinetic text) or `--style images`
   (his AI pictures in `episodes/<slug>/images/`, used in name order).

Blender is not used for episodes (he asked: it is far too slow). His voice and images stay out of git (.gitignore);
`story.txt`, `title.txt` and `plan.json` may be committed.

## The phone app (he can make episodes without Claude)

`docs/index.html` (GitHub Pages: https://aswa01.github.io/derb-horror-kit0/, served from `horror-kit` /docs) sends a
folder to `inbox/<name>/` (story.txt, voice.*, optional title.txt, style.txt, images/) with his fine-grained token;
`.github/workflows/montage.yml` runs `studio/app.py` on it and publishes release `ep-<name>` (episode, Short, thumbnail,
SRT), which the page lists. Without a title, `plan.auto_title` names the episode. If a run fails, read its log with
`gh api repos/aswa01/derb-horror-kit0/actions/runs/<id>/jobs`, fix the code, push, and rerun the folder from the
Actions tab (workflow_dispatch with the folder name).

The page's «لقطات مجانية» tab splits a story into scenes, maps Darija words to English searches (`DICT` in
docs/index.html), searches Pexels and Pixabay from the browser with his own keys (kept on his phone), and commits the
chosen items to `packs/<name>/pack.json`; `.github/workflows/packs.yml` runs `studio/pack.py` and publishes release
`pack-<name>` (one ZIP in scene order with scenes.txt and credits.txt). Never put his API keys in the repository.

## When he asks for an episode without a recording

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
