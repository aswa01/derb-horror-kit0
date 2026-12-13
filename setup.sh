#!/usr/bin/env bash
# Installs the Python libraries if missing, fetches the Cairo Arabic font (SIL OFL) and builds the C kernel.
set -euo pipefail
cd "$(dirname "$0")"

if ! python3 -c "import numpy, scipy, cv2, PIL, fontTools, brotli" 2>/dev/null; then
  pip install --quiet numpy scipy opencv-python-headless pillow fonttools brotli 2>/dev/null \
    || pip install --quiet --break-system-packages numpy scipy opencv-python-headless pillow fonttools brotli
fi

if [ ! -f Cairo-900.ttf ] || [ ! -f Cairo-700.ttf ]; then
  rm -rf .fonts_dl && mkdir -p .fonts_dl
  (cd .fonts_dl && npm pack @fontsource/cairo --silent >/dev/null && tar -xzf fontsource-cairo-*.tgz)
  python3 -I - <<'EOF'
from fontTools.ttLib import TTFont
for w in ("900", "700"):
    t = TTFont(f".fonts_dl/package/files/cairo-arabic-{w}-normal.woff2")
    t.flavor = None
    t.save(f"Cairo-{w}.ttf")
EOF
fi

gcc -O3 -march=native -ffast-math -shared -fPIC -o libderb.so derb.c -lm
echo "setup ok"
