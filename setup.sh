#!/usr/bin/env bash
# Installs the Python libraries if missing, fetches the Arabic fonts (all SIL OFL, from Fontsource)
# and builds the C kernels.
set -euo pipefail
cd "$(dirname "$0")"

PKGS="numpy scipy opencv-python-headless pillow fonttools brotli cairocffi noisereduce pyloudnorm librosa"
if ! python3 -c "import numpy, scipy, cv2, PIL, fontTools, brotli, cairocffi, noisereduce, pyloudnorm, librosa" 2>/dev/null; then
  pip install --quiet $PKGS 2>/dev/null || pip install --quiet --break-system-packages $PKGS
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

# Extra fonts for the style versions in styles/
mkdir -p .fonts_dl fonts
for spec in amiri:700:Amiri-700 aref-ruqaa:700:ArefRuqaa-700 lalezar:400:Lalezar-400 rakkas:400:Rakkas-400; do
  IFS=: read -r pkg w out <<< "$spec"
  if [ ! -f "fonts/$out.ttf" ]; then
    rm -rf ".fonts_dl/$pkg" .fonts_dl/fontsource-"$pkg"-*.tgz
    (cd .fonts_dl && npm pack "@fontsource/$pkg" --silent >/dev/null && mkdir -p "$pkg" && tar -xzf fontsource-"$pkg"-*.tgz -C "$pkg")
    python3 -I - "$pkg" "$w" "$out" <<'EOF'
import sys
from fontTools.ttLib import TTFont
pkg, w, out = sys.argv[1:4]
t = TTFont(f".fonts_dl/{pkg}/package/files/{pkg}-arabic-{w}-normal.woff2")
t.flavor = None
t.save(f"fonts/{out}.ttf")
EOF
  fi
done

# Full Cairo (Arabic + Latin subsets merged) for captions: the Arabic subset alone has no . « » ! :
if [ ! -f fonts/CairoFull-700.ttf ] || [ ! -f fonts/CairoFull-900.ttf ]; then
  if [ ! -f .fonts_dl/package/files/cairo-latin-700-normal.woff2 ]; then
    rm -rf .fonts_dl/package .fonts_dl/fontsource-cairo-*.tgz
    (cd .fonts_dl && npm pack @fontsource/cairo --silent >/dev/null && tar -xzf fontsource-cairo-*.tgz)
  fi
  python3 -I - <<'EOF'
from fontTools.ttLib import TTFont
from fontTools import merge
for w in ("700", "900"):
    paths = []
    for sub in ("arabic", "latin"):
        t = TTFont(f".fonts_dl/package/files/cairo-{sub}-{w}-normal.woff2")
        t.flavor = None
        t.save(f".fonts_dl/cairo-{sub}-{w}.ttf")
        paths.append(f".fonts_dl/cairo-{sub}-{w}.ttf")
    merge.Merger().merge(paths).save(f"fonts/CairoFull-{w}.ttf")
EOF
fi

gcc -O3 -march=native -ffast-math -shared -fPIC -o libderb.so derb.c -lm
gcc -O3 -march=native -ffast-math -shared -fPIC -o styles/libstyles.so styles/styles.c -lm
echo "setup ok"
