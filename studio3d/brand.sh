#!/usr/bin/env bash
# المقدمة والخاتمة الثابتتان بأمر واحد. لا يتغير إلا العنوان:
#   ./studio3d/brand.sh "دار الكرا" [24|30] [v]      الناتج: out/brand/intro.mp4 و out/brand/outro.mp4
# الخاتمة تُصوَّر مرة واحدة وتُستعمل من جديد (احذف الملف إن عدّلتها). رقم الإطارات: مثل فيديو القصة.
set -euo pipefail
cd "$(dirname "$0")/.."
T="${1:?اكتب عنوان الحلقة}"; F="${2:-24}"; V=(); S=""; [ "${3:-}" = v ] && { V=(--v); S=_v; }
O=out/brand; mkdir -p $O; OUT=$O/outro${S}_$F.mp4
rm -f $O/intro$S.mp4.p*.mp4
python3 -I studio3d/fx.py studio3d/films/intro.cues.json $O/intro.wav
python3 -I studio3d/render.py intro --title "$T" ${V[@]+"${V[@]}"} --fps "$F" --audio $O/intro.wav --out $O/intro$S.mp4
if [ ! -f "$OUT" ]; then
  python3 -I studio3d/fx.py studio3d/films/outro.cues.json $O/outro.wav
  python3 -I studio3d/render.py outro ${V[@]+"${V[@]}"} --fps "$F" --audio $O/outro.wav --out "$OUT"
fi
cp "$OUT" $O/outro$S.mp4
echo "ok: $O/intro$S.mp4  $O/outro$S.mp4"
