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

echo "==> 3. Rendering all projects from self-describing props..."
python3 - "$ROOT" <<'PY'
import json
import subprocess
import sys
from pathlib import Path

root = Path(sys.argv[1])
remotion = root / "renderers/remotion"
out_dir = root / "output"

specs = []
for path in sorted((root / "projects").glob("*/props*.json")):
    data = json.loads(path.read_text(encoding="utf-8"))
    render = data.get("render")
    if not render:
        continue
    sort_key = render.get("still") or render.get("video") or path.name
    specs.append((sort_key, path, render))

specs.sort(key=lambda item: item[0])

for _, path, render in specs:
    if still := render.get("still"):
        print(f"  [still] {still} <- {path.relative_to(root)}")
        subprocess.run(
            ["npx", "remotion", "still", "ChartStill", str(out_dir / still), f"--props={path}"],
            cwd=remotion,
            check=True,
        )

for _, path, render in specs:
    if video := render.get("video"):
        print(f"  [video] {video} <- {path.relative_to(root)}")
        subprocess.run(
            ["npx", "remotion", "render", "Chart", str(out_dir / video), f"--props={path}"],
            cwd=remotion,
            check=True,
        )
PY

echo "==> Done! Outputs in $ROOT/output/"
