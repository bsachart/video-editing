#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REMOTION="$ROOT/renderers/remotion"

echo "==> 1. Fetching official Federal Reserve Z.1 data from FRED..."
python3 "$ROOT/scripts/fetch_fed_z1.py"

echo "==> 1b. Generating frame-locked copyright-free audio tracks..."
python3 "$ROOT/scripts/generate_audio.py"

echo "==> 2. Installing Remotion dependencies (if needed)..."
cd "$REMOTION"
if [ ! -d node_modules ]; then
  npm install
fi

mkdir -p "$ROOT/output"

echo "==> 3. Rendering static PNGs..."
npx remotion still LineChart "$ROOT/output/01-foreign-share.png" \
  --frame=419 --props="$ROOT/projects/2026-12-citadel-foreign-ownership/props-share.json"

npx remotion still DivergingBar "$ROOT/output/02-foreign-purchases.png" \
  --frame=419 --props="$ROOT/projects/2026-12-citadel-foreign-ownership/props-purchases.json"

npx remotion still LineChart "$ROOT/output/03-household-equities-nw.png" \
  --frame=419 --props="$ROOT/projects/2026-12-citadel-household-equities-nw/props.json"

npx remotion still LineChart "$ROOT/output/04-household-cash.png" \
  --frame=419 --props="$ROOT/projects/2026-12-citadel-household-cash/props.json"

npx remotion still LineChart "$ROOT/output/05-etf-vs-mutual.png" \
  --frame=419 --props="$ROOT/projects/2026-12-citadel-etf-vs-mutual/props.json"

npx remotion still DivergingBar "$ROOT/output/06-net-issuance.png" \
  --frame=419 --props="$ROOT/projects/2026-12-citadel-net-issuance/props.json"

npx remotion still HorizontalBarTable "$ROOT/output/07-net-worth-q1-q3.png" \
  --frame=0 --props="$ROOT/projects/2026-12-citadel-net-worth-q1-q3/props-cumulative.json"

npx remotion still StackedAreaZoom "$ROOT/output/08-wealth-cohorts-final.png" \
  --frame=650 --props="$ROOT/projects/2026-12-citadel-wealth-cohorts/props.json"

echo "==> 4. Rendering animated MP4s..."
npx remotion render LineChart "$ROOT/output/01-foreign-share.mp4" \
  --props="$ROOT/projects/2026-12-citadel-foreign-ownership/props-share.json"

npx remotion render LineChart "$ROOT/output/03-household-equities-nw.mp4" \
  --props="$ROOT/projects/2026-12-citadel-household-equities-nw/props.json"

npx remotion render LineChart "$ROOT/output/04-household-cash.mp4" \
  --props="$ROOT/projects/2026-12-citadel-household-cash/props.json"

npx remotion render StackedAreaZoom "$ROOT/output/08-wealth-cohorts-zoom.mp4" \
  --props="$ROOT/projects/2026-12-citadel-wealth-cohorts/props.json"

echo "==> Done! Outputs in $ROOT/output/"
