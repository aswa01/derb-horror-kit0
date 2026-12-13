#!/usr/bin/env bash
# Usage: ./episode.sh "عنوان الحلقة" [h|v]
# Renders the intro with the episode title and the subscribe outro, both with sound, into out/episode/.
# h = horizontal 1920x1080 for YouTube videos (default), v = vertical 1080x1920 for Shorts.
set -euo pipefail
cd "$(dirname "$0")"

TITLE="$1"
O="${2:-h}"
N=$([ "$O" = v ] && echo vertical || echo horizontal)
mkdir -p out/tmp out/episode

python3 -I sfx.py intro out/tmp/intro.wav
python3 -I sfx.py outro out/tmp/outro.wav
DERB_TITLE="$TITLE" python3 -I scene.py intro "$O" render out/tmp/intro_ep.mp4
python3 -I scene.py outro "$O" render out/tmp/outro_ep.mp4

for m in intro outro; do
  ffmpeg -v error -y -i "out/tmp/${m}_ep.mp4" -i "out/tmp/${m}.wav" -map 0:v -map 1:a \
    -c:v copy -c:a aac -b:a 256k -shortest -movflags +faststart "out/episode/${m}_${N}.mp4"
done
echo "episode ready: out/episode/intro_${N}.mp4 out/episode/outro_${N}.mp4"
