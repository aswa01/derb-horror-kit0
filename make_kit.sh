#!/usr/bin/env bash
# Builds the whole kit into out/derb_al_modlim_horror_kit (run ./setup.sh once first).
set -euo pipefail
cd "$(dirname "$0")"

K=out/derb_al_modlim_horror_kit
mkdir -p "$K/01_intro_outro" out/tmp

python3 -I sfx.py pack "$K/04_sfx"
python3 -I sfx.py intro out/tmp/intro.wav
python3 -I sfx.py outro out/tmp/outro.wav

for m in intro outro; do
  for o in v h; do
    n=$([ "$o" = v ] && echo vertical || echo horizontal)
    python3 -I scene.py "$m" "$o" render "out/tmp/${m}_${o}.mp4"
    ffmpeg -v error -y -i "out/tmp/${m}_${o}.mp4" -i "out/tmp/${m}.wav" -map 0:v -map 1:a \
      -c:v copy -c:a aac -b:a 256k -shortest -movflags +faststart "$K/01_intro_outro/derb_${m}_${n}.mp4"
  done
done

python3 -I overlays.py "$K"
cp "دليل_الاستخدام.txt" "$K/"
echo "kit ready in $K"
