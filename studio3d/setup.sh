#!/usr/bin/env bash
# مرة واحدة في كل جلسة: المكتبات ومتصفح التصوير
set -euo pipefail
cd "$(dirname "$0")"
npm i --silent
PK="numpy scipy librosa noisereduce pyloudnorm playwright"
python3 -c "import numpy,scipy,librosa,noisereduce,pyloudnorm,playwright" 2>/dev/null || pip install -q $PK 2>/dev/null || pip install -q --break-system-packages $PK
[ -n "${CHROME_PATH:-}" ] || [ -x /opt/pw-browsers/chromium ] || python3 - <<'P' || python3 -m playwright install chromium
from playwright.sync_api import sync_playwright
with sync_playwright() as p: p.chromium.launch().close()
P
echo "setup3d ok"
